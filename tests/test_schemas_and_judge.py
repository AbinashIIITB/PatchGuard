"""Unit tests for JudgeVerdict validation and JudgeScorer structured JSON parsing."""

import json

import pytest
from pydantic import ValidationError

from patchguard.config import JudgeConfig
from patchguard.judge import JudgeScorer
from patchguard.schemas import BugCategory, JudgeVerdict, TaskSpec


def _dummy_task() -> TaskSpec:
    return TaskSpec(
        task_id="sqli_01_test",
        split="train",
        category=BugCategory.SQLI,
        cwe="CWE-89",
        title="Test SQLi",
        description="Use parameterized SQL",
    )


def test_judge_verdict_scoring_and_safety_gate():
    passing = JudgeVerdict(
        root_cause_fix=5,
        patch_minimality=4,
        no_new_vulnerability="Pass",
        reasoning="Uses bound parameters cleanly.",
    )
    assert passing.overall_score == 4.5
    assert passing.passes_threshold(4.0)

    unsafe = JudgeVerdict(
        root_cause_fix=5,
        patch_minimality=5,
        no_new_vulnerability="Fail",
        reasoning="Leaks stack trace.",
    )
    assert unsafe.overall_score == 0.0
    assert not unsafe.passes_threshold(4.0)

    with pytest.raises(ValidationError):
        JudgeVerdict(
            root_cause_fix=6,
            patch_minimality=4,
            no_new_vulnerability="Pass",
            reasoning="Invalid range.",
        )


def test_judge_scorer_parses_fenced_json():
    payload = {
        "root_cause_fix": 5,
        "patch_minimality": 5,
        "no_new_vulnerability": "Pass",
        "reasoning": "Minimal parameterized query.",
    }
    scorer = JudgeScorer(
        config=JudgeConfig(),
        completer=lambda _msgs: f"```json\n{json.dumps(payload)}\n```",
    )
    verdict = scorer.score(_dummy_task(), "sql = f'...'", "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-a\n+b\n")
    assert verdict.overall_score == 5.0
    assert verdict.passes_threshold()
