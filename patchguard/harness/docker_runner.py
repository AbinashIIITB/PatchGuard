"""Ephemeral Docker container runner for executing patches safely via pytest."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from docker.errors import APIError, ContainerError, ImageNotFound

import docker
from patchguard.config import SandboxConfig
from patchguard.schemas import SandboxRunResult, TaskSpec

_RESULT_MARKER = "__PATCHGUARD_JSON__:"

_SANDBOX_SCRIPT = r"""
set -u
export PYTHONPATH=/workspace
export PYTHONDONTWRITEBYTECODE=1

APPLY_OK=1
APPLY_ERR=""
if [ -f /patch/candidate.patch ]; then
    if ! git -C /workspace apply --whitespace=nowarn /patch/candidate.patch 2>/tmp/apply.err; then
        APPLY_OK=0
        APPLY_ERR="$(cat /tmp/apply.err)"
    fi
fi

EXPLOIT_RC=-1
REGRESSION_RC=-1
if [ "$APPLY_OK" -eq 1 ]; then
    pytest -q --tb=short --timeout=10 -o cache_dir=/tmp/.pytest_cache /tests/test_exploit.py \
        >/tmp/exploit.out 2>&1
    EXPLOIT_RC=$?
    pytest -q --tb=short --timeout=10 -o cache_dir=/tmp/.pytest_cache /tests/test_regression.py \
        >/tmp/regression.out 2>&1
    REGRESSION_RC=$?
fi

python3 - <<'PY' "$APPLY_OK" "$APPLY_ERR" "$EXPLOIT_RC" "$REGRESSION_RC"
import json, pathlib, sys
apply_ok = sys.argv[1] == "1"
apply_err = sys.argv[2]
exploit_rc = int(sys.argv[3])
regression_rc = int(sys.argv[4])
exploit_out = pathlib.Path("/tmp/exploit.out").read_text(errors="replace") if pathlib.Path("/tmp/exploit.out").exists() else ""
regression_out = pathlib.Path("/tmp/regression.out").read_text(errors="replace") if pathlib.Path("/tmp/regression.out").exists() else ""
payload = {
    "patch_applied": apply_ok,
    "apply_error": apply_err[-4000:],
    "exit_code_exploit": exploit_rc,
    "exit_code_regression": regression_rc,
    "exploit_output": exploit_out[-8000:],
    "regression_output": regression_out[-8000:],
}
print("__PATCHGUARD_JSON__:" + json.dumps(payload))
PY
"""


class DockerSandboxRunner:
    """Runs git apply + dual pytest suites in an isolated --network=none container."""

    def __init__(self, config: SandboxConfig | None = None) -> None:
        self.config = config or SandboxConfig()
        self._client: docker.DockerClient | None = None

    @property
    def client(self) -> docker.DockerClient:
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    def ensure_image(self) -> None:
        """Verify the sandbox image exists locally."""
        try:
            self.client.images.get(self.config.image)
        except ImageNotFound as exc:
            raise RuntimeError(
                f"Sandbox image '{self.config.image}' not found. "
                "Run ./scripts/build_sandbox_image.sh first."
            ) from exc

    def _stage_workspace(self, task: TaskSpec, dest_dir: Path) -> None:
        """Copy mutable task source files into staging directory and initialize git."""
        assert task.task_dir is not None, "TaskSpec.task_dir must be set"
        for rel_file in task.target_files:
            src = task.task_dir / rel_file
            dst = dest_dir / rel_file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        subprocess.run(["git", "init", "-q"], cwd=dest_dir, check=True)
        subprocess.run(["git", "config", "user.name", "sandbox"], cwd=dest_dir, check=True)
        subprocess.run(
            ["git", "config", "user.email", "sandbox@patchguard.local"], cwd=dest_dir, check=True
        )
        subprocess.run(["git", "add", "."], cwd=dest_dir, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "baseline"],
            cwd=dest_dir,
            check=True,
        )
        # Ensure container uid 10001 can read and write inside ephemeral staged /workspace
        for root, dirs, files in os.walk(dest_dir):
            os.chmod(root, 0o777)
            for d in dirs:
                os.chmod(Path(root) / d, 0o777)
            for f in files:
                os.chmod(Path(root) / f, 0o666)

    def run(self, task: TaskSpec, candidate_diff: str | None = None) -> SandboxRunResult:
        """Execute exploit and regression tests for `task`, optionally applying `candidate_diff`."""
        if task.task_dir is None:
            raise ValueError(f"Task {task.task_id} is missing task_dir")

        self.ensure_image()
        start = time.perf_counter()

        with tempfile.TemporaryDirectory(prefix=f"pg_{task.task_id}_") as tmp_root_str:
            tmp_root = Path(tmp_root_str)
            workspace_dir = tmp_root / "workspace"
            patch_dir = tmp_root / "patch"
            workspace_dir.mkdir(parents=True)
            patch_dir.mkdir(parents=True)

            self._stage_workspace(task, workspace_dir)

            if candidate_diff is not None and candidate_diff.strip():
                patch_file = patch_dir / "candidate.patch"
                normalized = candidate_diff if candidate_diff.endswith("\n") else candidate_diff + "\n"
                patch_file.write_text(normalized, encoding="utf-8")
                os.chmod(patch_file, 0o644)
            os.chmod(patch_dir, 0o755)

            tests_dir = (task.task_dir / "tests").resolve()
            volumes = {
                str(workspace_dir.resolve()): {"bind": "/workspace", "mode": "rw"},
                str(tests_dir): {"bind": "/tests", "mode": "ro"},
                str(patch_dir.resolve()): {"bind": "/patch", "mode": "ro"},
            }

            container = None
            timed_out = False
            raw_logs = ""
            try:
                container = self.client.containers.create(
                    image=self.config.image,
                    command=["sh", "-c", _SANDBOX_SCRIPT],
                    working_dir="/workspace",
                    volumes=volumes,
                    network_mode=self.config.network_mode,
                    read_only=True,
                    tmpfs={
                        "/tmp": "rw,nosuid,nodev,size=128m",
                        "/home/sandbox/.cache": "rw,nosuid,nodev,size=64m",
                    },
                    mem_limit=self.config.mem_limit,
                    nano_cpus=self.config.nano_cpus,
                    pids_limit=self.config.pids_limit,
                    cap_drop=["ALL"],
                    security_opt=["no-new-privileges:true"],
                    detach=True,
                )
                container.start()
                try:
                    container.wait(timeout=self.config.timeout_seconds)
                except Exception as exc:  # noqa: BLE001 - requests/urllib3 read timeout varies by transport
                    _ = exc
                    timed_out = True
                    try:
                        container.kill()
                    except APIError:
                        pass
                raw_logs = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
            except (ContainerError, APIError) as exc:
                duration_ms = (time.perf_counter() - start) * 1000.0
                return SandboxRunResult(
                    task_id=task.task_id,
                    patch_applied=False,
                    apply_error=f"Docker execution error: {exc}",
                    duration_ms=round(duration_ms, 2),
                )
            finally:
                if container is not None:
                    try:
                        container.remove(force=True)
                    except APIError:
                        pass

        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if timed_out:
            return SandboxRunResult(
                task_id=task.task_id,
                patch_applied=False,
                apply_error="Container execution timed out",
                exploit_output=raw_logs[-4000:],
                timed_out=True,
                duration_ms=duration_ms,
            )

        parsed = self._parse_marker(raw_logs)
        if parsed is None:
            return SandboxRunResult(
                task_id=task.task_id,
                patch_applied=False,
                apply_error=f"Missing sandbox telemetry marker. Logs:\n{raw_logs[-2000:]}",
                duration_ms=duration_ms,
            )

        patch_applied = bool(parsed["patch_applied"])
        exit_exploit = int(parsed["exit_code_exploit"])
        exit_regression = int(parsed["exit_code_regression"])
        return SandboxRunResult(
            task_id=task.task_id,
            patch_applied=patch_applied,
            apply_error=str(parsed.get("apply_error", "")),
            exploit_passed=patch_applied and exit_exploit == 0,
            regression_passed=patch_applied and exit_regression == 0,
            exploit_output=str(parsed.get("exploit_output", "")),
            regression_output=str(parsed.get("regression_output", "")),
            exit_code_exploit=exit_exploit,
            exit_code_regression=exit_regression,
            duration_ms=duration_ms,
        )

    @staticmethod
    def _parse_marker(logs: str) -> dict | None:
        for line in reversed(logs.splitlines()):
            if line.startswith(_RESULT_MARKER):
                payload = line[len(_RESULT_MARKER) :]
                try:
                    return json.loads(payload)
                except json.JSONDecodeError:
                    return None
        return None
