"""3-way held-out benchmark runner and failure-mode taxonomy."""

from patchguard.benchmark.report import format_benchmark_markdown, save_benchmark_report
from patchguard.benchmark.runner import evaluate_model_on_split, run_three_way_benchmark
from patchguard.benchmark.taxonomy import (
    FAILURE_DESCRIPTIONS,
    breakdown_by_category,
    summarize_failures,
)

__all__ = [
    "FAILURE_DESCRIPTIONS",
    "breakdown_by_category",
    "evaluate_model_on_split",
    "format_benchmark_markdown",
    "run_three_way_benchmark",
    "save_benchmark_report",
    "summarize_failures",
]
