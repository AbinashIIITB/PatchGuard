"""Failure-mode taxonomy aggregation and human-readable diagnostic reporting."""

from __future__ import annotations

from collections import Counter, defaultdict

from patchguard.schemas import EvaluationResult, FailureMode

FAILURE_DESCRIPTIONS: dict[FailureMode, str] = {
    FailureMode.MALFORMED_DIFF: "Model emitted invalid unified diff headers or prose that failed diff parsing.",
    FailureMode.EMPTY_PATCH: "Model returned empty output with no diff hunks.",
    FailureMode.DISALLOWED_FILE_EDIT: "Diff attempted to modify tests or paths outside target service files.",
    FailureMode.APPLY_FAILED: "Unified diff context lines did not match `app.py` during `git apply`.",
    FailureMode.HALLUCINATED_IMPORT: "Patched code imported a non-existent module or symbol (`ImportError` / `ModuleNotFoundError`).",
    FailureMode.SYNTAX_OR_RUNTIME_CRASH: "Patched code introduced `SyntaxError` or `IndentationError`.",
    FailureMode.BROKE_FUNCTIONAL_TEST: "Exploit was blocked, but normal API behavior broke (`test_regression.py` failed).",
    FailureMode.PARTIAL_FIX_BYPASSABLE: "Regression tests passed, but vulnerability remained exploitable (`test_exploit.py` failed).",
    FailureMode.BOTH_SUITES_FAILED: "Both exploit and functional regression suites failed after patch application.",
    FailureMode.TIMEOUT: "Sandbox execution exceeded container time cap (e.g., deadlock or infinite loop).",
    FailureMode.LOW_RUBRIC_SCORE: "Passed both suites, but failed LLM-as-a-Judge minimality or safety rubric (<4/5).",
}


def summarize_failures(results: list[EvaluationResult]) -> dict[str, int]:
    """Count occurrences of each FailureMode across failed evaluations."""
    counts = Counter(r.failure_mode.value for r in results if r.failure_mode != FailureMode.NONE)
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def breakdown_by_category(results: list[EvaluationResult]) -> dict[str, dict[str, int]]:
    """Group failure counts by bug category (sqli, idor, race_condition, etc.)."""
    grouped: dict[str, Counter[str]] = defaultdict(Counter)
    for res in results:
        if res.failure_mode != FailureMode.NONE:
            grouped[res.category.value][res.failure_mode.value] += 1
    return {cat: dict(cnt) for cat, cnt in sorted(grouped.items())}
