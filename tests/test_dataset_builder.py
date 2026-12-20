"""Unit tests for multi-turn traceback repair and rejection-sampling dataset filtering."""

import json
from pathlib import Path

from patchguard.config import JudgeConfig, RFTConfig
from patchguard.harness import load_tasks
from patchguard.judge import JudgeScorer
from patchguard.rft import LLMResponse, PatchGenerator, RejectionSamplingFactory
from patchguard.schemas import EvaluationResult, FailureMode, SandboxRunResult


class _FakeClient:
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages, *, temperature=0.0, max_tokens=1600):
        self.calls.append(messages)
        idx = min(len(self.calls) - 1, len(self._responses) - 1)
        return LLMResponse(
            text=self._responses[idx],
            latency_ms=100.0,
            prompt_tokens=100,
            completion_tokens=50,
            estimated_cost_usd=0.001,
        )


class _FakeEvaluator:
    def __init__(self, outcomes: list[tuple[bool, bool]]) -> None:
        self._outcomes = outcomes
        self._idx = 0

    def evaluate_patch(self, task, raw_patch_output, *, already_extracted=False):
        exp_ok, reg_ok = self._outcomes[min(self._idx, len(self._outcomes) - 1)]
        self._idx += 1
        sb = SandboxRunResult(
            task_id=task.task_id,
            patch_applied=True,
            exploit_passed=exp_ok,
            regression_passed=reg_ok,
            exploit_output="" if exp_ok else "AssertionError: still exploitable",
            regression_output="" if reg_ok else "AssertionError: broken endpoint",
        )
        return EvaluationResult(
            task_id=task.task_id,
            split=task.split,
            category=task.category,
            candidate_diff=raw_patch_output,
            sandbox=sb,
            failure_mode=FailureMode.NONE if sb.both_passed else FailureMode.PARTIAL_FIX_BYPASSABLE,
        )


def test_multiturn_repair_and_rft_filtering(tmp_path: Path):
    task = load_tasks("train")[0]
    # Candidate 0: fails turn 1, repairs on turn 2, judge approves (5/5)
    # Candidate 1: passes tests on turn 1, judge rejects (2/5 < 4.0)
    client = _FakeClient(
        [
            "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-bad\n+partial\n",
            "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-bad\n+good\n",
            "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-bad\n+hacky\n",
        ]
    )
    evaluator = _FakeEvaluator([(False, True), (True, True), (True, True)])
    judge_scores = iter(
        [
            json.dumps(
                {
                    "root_cause_fix": 5,
                    "patch_minimality": 5,
                    "no_new_vulnerability": "Pass",
                    "reasoning": "Clean fix.",
                }
            ),
            json.dumps(
                {
                    "root_cause_fix": 2,
                    "patch_minimality": 3,
                    "no_new_vulnerability": "Pass",
                    "reasoning": "Hacky workaround.",
                }
            ),
        ]
    )
    judge = JudgeScorer(JudgeConfig(), completer=lambda _m: next(judge_scores))
    out_verified = tmp_path / "verified.jsonl"
    out_traj = tmp_path / "trajs.jsonl"

    rft_cfg = RFTConfig(
        split="train",
        candidates_per_task=2,
        max_repair_turns=3,
        min_rubric_score=4.0,
        output_jsonl=out_verified,
        trajectories_jsonl=out_traj,
    )
    factory = RejectionSamplingFactory(
        config=rft_cfg,
        generator=PatchGenerator(client=client, evaluator=evaluator),
        judge=judge,
    )
    verified, trajs = factory.run(tasks=[task])

    assert len(trajs) == 2
    assert trajs[0].accepted is True
    assert len(trajs[0].turns) == 2
    assert trajs[1].accepted is False
    assert trajs[1].rejection_reason == FailureMode.LOW_RUBRIC_SCORE.value
    assert len(verified) == 1
    assert verified[0]["turns_used"] == 2
    assert out_verified.exists() and out_traj.exists()
