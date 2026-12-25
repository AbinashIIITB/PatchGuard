"""Markdown and JSON report generator for 3-way held-out benchmarks."""

from __future__ import annotations

import json
from pathlib import Path

from patchguard.benchmark.taxonomy import FAILURE_DESCRIPTIONS
from patchguard.schemas import FailureMode, ModelBenchmarkSummary


def format_benchmark_markdown(summaries: list[ModelBenchmarkSummary]) -> str:
    """Render the README-ready 3-way benchmark table and failure taxonomy breakdown."""
    lines = [
        "| Model | Exploit Blocked (%) | Regression Pass (%) | Both Pass (Pass@1) | Rubric Score | P50 / P95 Latency (ms) | Est. Cost / 1k Runs |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        rubric = f"{s.avg_rubric_score:.2f} / 5.0" if s.avg_rubric_score is not None else "—"
        lines.append(
            f"| {s.model_name} "
            f"| {s.exploit_blocked_pct:.1f}% "
            f"| {s.regression_pass_pct:.1f}% "
            f"| {s.both_pass_pct:.1f}% "
            f"| {rubric} "
            f"| {s.p50_latency_ms:.0f} / {s.p95_latency_ms:.0f} ms "
            f"| ${s.est_cost_per_1k_usd:.3f} |"
        )

    lines.extend(["", "### Failure-Mode Taxonomy Counts", ""])
    all_modes = sorted({m for s in summaries for m in s.failure_counts})
    if not all_modes:
        lines.append("No failures recorded across evaluated models.")
    else:
        header = "| Failure Mode | Description | " + " | ".join(s.model_name for s in summaries) + " |"
        sep = "|---|---|" + "|".join("---:" for _ in summaries) + "|"
        lines.extend([header, sep])
        for mode_str in all_modes:
            try:
                desc = FAILURE_DESCRIPTIONS.get(FailureMode(mode_str), "")
            except ValueError:
                desc = ""
            counts = " | ".join(str(s.failure_counts.get(mode_str, 0)) for s in summaries)
            lines.append(f"| `{mode_str}` | {desc} | {counts} |")

    return "\n".join(lines) + "\n"


def save_benchmark_report(
    summaries: list[ModelBenchmarkSummary],
    *,
    markdown_path: Path,
    json_path: Path,
    raw_details: dict | None = None,
) -> None:
    """Persist benchmark results as Markdown and structured JSON."""
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    markdown_path.write_text(format_benchmark_markdown(summaries), encoding="utf-8")
    payload = {
        "summaries": [s.model_dump(mode="json") for s in summaries],
        "details": raw_details or {},
    }
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
