"""Multi-turn patch generator with pytest traceback repair feedback."""

from __future__ import annotations

from patchguard.harness import TaskEvaluator
from patchguard.rft.llm_client import LLMClient, LLMResponse
from patchguard.schemas import EvaluationResult, RepairTurn, SandboxRunResult, TaskSpec, Trajectory

PATCH_SYSTEM_PROMPT = """You are a senior Python backend security engineer.
Given a FastAPI service (`app.py`) with a security or concurrency vulnerability, output ONLY a minimal, valid unified diff (`--- a/app.py` / `+++ b/app.py` / `@@ ... @@`) that fixes the root cause without breaking existing API behavior.
Do not modify test files, and do not include prose outside a ```diff code block."""


def build_initial_prompt(task: TaskSpec, buggy_source: str) -> list[dict[str, str]]:
    """Build the initial prompt sent to teacher or fine-tuned patcher models."""
    user_prompt = (
        f"Fix the vulnerability in `app.py`.\n\n"
        f"Task: {task.title}\n"
        f"Category: {task.category.value} ({task.cwe})\n"
        f"Requirements: {task.description}\n\n"
        f"```python\n{buggy_source.strip()}\n```\n\n"
        "Output ONLY a valid unified diff patching `a/app.py` -> `b/app.py`."
    )
    return [
        {"role": "system", "content": PATCH_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def format_traceback_feedback(sandbox: SandboxRunResult) -> str:
    """Summarize git-apply or pytest failures to guide the next repair turn."""
    if not sandbox.patch_applied:
        return (
            "Your previous diff failed to apply cleanly with `git apply`:\n"
            f"```\n{sandbox.apply_error.strip()[:1500]}\n```\n"
            "Please emit a clean, properly anchored unified diff against the original `app.py`."
        )
    parts: list[str] = ["Your previous diff applied, but sandbox tests failed:"]
    if not sandbox.exploit_passed:
        parts.append(
            "### Exploit Suite Failure (vulnerability still exploitable)\n"
            f"```\n{sandbox.exploit_output.strip()[-1800:]}\n```"
        )
    if not sandbox.regression_passed:
        parts.append(
            "### Functional Regression Suite Failure (normal behavior broken)\n"
            f"```\n{sandbox.regression_output.strip()[-1800:]}\n```"
        )
    parts.append("Fix the issue and output ONLY a corrected unified diff for `app.py`.")
    return "\n\n".join(parts)


class PatchGenerator:
    """Generates candidate patches and optionally runs multi-turn traceback repairs."""

    def __init__(self, client: LLMClient, evaluator: TaskEvaluator) -> None:
        self.client = client
        self.evaluator = evaluator

    def generate_trajectory(
        self,
        task: TaskSpec,
        *,
        candidate_index: int = 0,
        max_turns: int = 3,
        temperature: float = 0.7,
    ) -> tuple[Trajectory, list[EvaluationResult], list[dict[str, str]]]:
        """Run 1..max_turns repair attempts on `task` and return trajectory + per-turn evals + final messages."""
        assert task.task_dir is not None
        buggy_source = (task.task_dir / "app.py").read_text(encoding="utf-8")
        messages = build_initial_prompt(task, buggy_source)

        turns: list[RepairTurn] = []
        eval_results: list[EvaluationResult] = []
        final_diff = ""
        accepted = False

        for turn_idx in range(1, max_turns + 1):
            resp: LLMResponse = self.client.chat(messages, temperature=temperature)
            ev = self.evaluator.evaluate_patch(task, resp.text)
            ev.generation_latency_ms = resp.latency_ms
            ev.prompt_tokens = resp.prompt_tokens
            ev.completion_tokens = resp.completion_tokens
            ev.estimated_cost_usd = resp.estimated_cost_usd
            eval_results.append(ev)

            turns.append(
                RepairTurn(
                    turn_index=turn_idx,
                    raw_response=resp.text,
                    extracted_diff=ev.candidate_diff,
                    sandbox=ev.sandbox,
                    failure_mode=ev.failure_mode,
                )
            )
            final_diff = ev.candidate_diff
            messages.append({"role": "assistant", "content": resp.text})

            if ev.sandbox.both_passed:
                accepted = True
                break

            if turn_idx < max_turns:
                messages.append(
                    {"role": "user", "content": format_traceback_feedback(ev.sandbox)}
                )

        traj = Trajectory(
            task_id=task.task_id,
            candidate_index=candidate_index,
            turns=turns,
            final_diff=final_diff,
            accepted=accepted,
            rejection_reason="" if accepted else (turns[-1].failure_mode.value if turns else "no_turns"),
        )
        return traj, eval_results, messages
