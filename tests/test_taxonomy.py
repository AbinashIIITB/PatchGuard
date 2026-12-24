"""Unit tests for failure-mode taxonomy classification and benchmark reporting."""

from patchguard.benchmark import (
    breakdown_by_category,
    format_benchmark_markdown,
    summarize_failures,
)
from patchguard.harness.evaluator import classify_sandbox_failure
from patchguard.schemas import (
    BugCategory,
    EvaluationResult,
    FailureMode,
    ModelBenchmarkSummary,
    SandboxRunResult,
)


def test_classify_sandbox_failure_modes():
    assert (
        classify_sandbox_failure(
            SandboxRunResult(task_id="t1", patch_applied=False), diff_error="malformed_diff"
        )
        == FailureMode.MALFORMED_DIFF
    )
    assert (
        classify_sandbox_failure(
            SandboxRunResult(task_id="t1", patch_applied=False, timed_out=True)
        )
        == FailureMode.TIMEOUT
    )
    assert (
        classify_sandbox_failure(
            SandboxRunResult(
                task_id="t1",
                patch_applied=True,
                exploit_passed=True,
                regression_passed=False,
            )
        )
        == FailureMode.BROKE_FUNCTIONAL_TEST
    )
    assert (
        classify_sandbox_failure(
            SandboxRunResult(
                task_id="t1",
                patch_applied=True,
                exploit_passed=False,
                regression_passed=True,
            )
        )
        == FailureMode.PARTIAL_FIX_BYPASSABLE
    )
    assert (
        classify_sandbox_failure(
            SandboxRunResult(
                task_id="t1",
                patch_applied=True,
                exploit_passed=False,
                regression_passed=False,
                exploit_output="ModuleNotFoundError: No module named 'fake_sec_lib'",
            )
        )
        == FailureMode.HALLUCINATED_IMPORT
    )


def test_taxonomy_aggregation_and_markdown():
    results = [
        EvaluationResult(
            task_id="t1",
            split="eval",
            category=BugCategory.SQLI,
            candidate_diff="",
            sandbox=SandboxRunResult(task_id="t1", patch_applied=False),
            failure_mode=FailureMode.MALFORMED_DIFF,
        ),
        EvaluationResult(
            task_id="t2",
            split="eval",
            category=BugCategory.IDOR,
            candidate_diff="diff",
            sandbox=SandboxRunResult(
                task_id="t2", patch_applied=True, exploit_passed=True, regression_passed=False
            ),
            failure_mode=FailureMode.BROKE_FUNCTIONAL_TEST,
        ),
    ]
    assert summarize_failures(results) == {"broke_functional_test": 1, "malformed_diff": 1}
    assert breakdown_by_category(results) == {
        "idor": {"broke_functional_test": 1},
        "sqli": {"malformed_diff": 1},
    }

    md = format_benchmark_markdown(
        [
            ModelBenchmarkSummary(
                model_name="TestModel",
                total_tasks=2,
                exploit_blocked_pct=50.0,
                regression_pass_pct=50.0,
                both_pass_pct=0.0,
                avg_rubric_score=4.5,
                p50_latency_ms=420.0,
                p95_latency_ms=890.0,
                est_cost_per_1k_usd=0.25,
                failure_counts={"malformed_diff": 1},
            )
        ]
    )
    assert "TestModel" in md
    assert "`malformed_diff`" in md
