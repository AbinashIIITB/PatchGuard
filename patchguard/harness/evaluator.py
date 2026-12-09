"""Task loading and end-to-end sandbox + failure-taxonomy evaluation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from patchguard.config import ROOT_DIR, SandboxConfig
from patchguard.harness.diff_utils import (
    DiffValidationError,
    extract_unified_diff,
    validate_diff_targets,
)
from patchguard.harness.docker_runner import DockerSandboxRunner
from patchguard.schemas import (
    EvaluationResult,
    FailureMode,
    SandboxRunResult,
    TaskSpec,
)

TASKS_DIR = ROOT_DIR / "tasks"


def load_task_spec(task_dir: Path) -> TaskSpec:
    """Load a single TaskSpec from `task.json`."""
    meta_path = task_dir / "task.json"
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    spec = TaskSpec(**data)
    spec.task_dir = task_dir
    return spec


def load_tasks(
    split: Literal["train", "eval", "all"] = "all",
    tasks_root: Path | None = None,
) -> list[TaskSpec]:
    """Load task specs for `train`, `eval`, or `all` splits sorted by task_id."""
    root = tasks_root or TASKS_DIR
    splits = ["train", "eval"] if split == "all" else [split]
    specs: list[TaskSpec] = []
    for sp in splits:
        split_dir = root / sp
        if not split_dir.exists():
            continue
        for child in sorted(split_dir.iterdir()):
            if child.is_dir() and (child / "task.json").exists():
                specs.append(load_task_spec(child))
    return sorted(specs, key=lambda t: t.task_id)


def classify_sandbox_failure(sandbox: SandboxRunResult, diff_error: str | None = None) -> FailureMode:
    """Map diff validation or sandbox pytest outcomes into the FailureMode taxonomy."""
    if diff_error == "empty_patch":
        return FailureMode.EMPTY_PATCH
    if diff_error == "disallowed_file_edit":
        return FailureMode.DISALLOWED_FILE_EDIT
    if diff_error == "malformed_diff":
        return FailureMode.MALFORMED_DIFF
    if sandbox.timed_out:
        return FailureMode.TIMEOUT
    if not sandbox.patch_applied:
        return FailureMode.APPLY_FAILED

    if sandbox.both_passed:
        return FailureMode.NONE

    combined_err = f"{sandbox.exploit_output}\n{sandbox.regression_output}"
    if "ModuleNotFoundError" in combined_err or "ImportError" in combined_err:
        return FailureMode.HALLUCINATED_IMPORT
    if "SyntaxError" in combined_err or "IndentationError" in combined_err:
        return FailureMode.SYNTAX_OR_RUNTIME_CRASH

    if sandbox.exploit_passed and not sandbox.regression_passed:
        return FailureMode.BROKE_FUNCTIONAL_TEST
    if not sandbox.exploit_passed and sandbox.regression_passed:
        return FailureMode.PARTIAL_FIX_BYPASSABLE
    return FailureMode.BOTH_SUITES_FAILED


class TaskEvaluator:
    """Validates candidate diffs and runs dual-suite Docker verification."""

    def __init__(self, sandbox_config: SandboxConfig | None = None) -> None:
        self.runner = DockerSandboxRunner(sandbox_config)

    def evaluate_patch(
        self,
        task: TaskSpec,
        raw_patch_output: str,
        *,
        already_extracted: bool = False,
    ) -> EvaluationResult:
        """Extract diff, check target paths, execute Docker suites, and classify failures."""
        diff_text = raw_patch_output if already_extracted else extract_unified_diff(raw_patch_output)

        try:
            validate_diff_targets(diff_text, task.target_files)
        except DiffValidationError as exc:
            sandbox = SandboxRunResult(
                task_id=task.task_id,
                patch_applied=False,
                apply_error=str(exc),
            )
            failure = classify_sandbox_failure(sandbox, diff_error=exc.code)
            return EvaluationResult(
                task_id=task.task_id,
                split=task.split,
                category=task.category,
                candidate_diff=diff_text,
                sandbox=sandbox,
                failure_mode=failure,
            )

        sandbox = self.runner.run(task, candidate_diff=diff_text)
        failure = classify_sandbox_failure(sandbox)
        return EvaluationResult(
            task_id=task.task_id,
            split=task.split,
            category=task.category,
            candidate_diff=diff_text,
            sandbox=sandbox,
            failure_mode=failure,
        )

    def evaluate_baseline_unpatched(self, task: TaskSpec) -> SandboxRunResult:
        """Run tests without applying any patch (exploit should fail, regression should pass)."""
        return self.runner.run(task, candidate_diff=None)
