"""3-way held-out benchmark runner comparing Base 7B, PatchGuard-7B QLoRA, and Frontier API."""

from __future__ import annotations

from patchguard.benchmark.report import save_benchmark_report
from patchguard.benchmark.taxonomy import breakdown_by_category, summarize_failures
from patchguard.config import BenchmarkConfig, BenchmarkModelConfig
from patchguard.harness import TaskEvaluator, load_tasks
from patchguard.judge import JudgeScorer
from patchguard.rft import LLMClient, PatchGenerator
from patchguard.schemas import EvaluationResult, FailureMode, ModelBenchmarkSummary, TaskSpec
from patchguard.serving.load_test import percentile


def _summarize_model_results(
    model_name: str,
    results: list[EvaluationResult],
) -> ModelBenchmarkSummary:
    total = max(len(results), 1)
    exploit_ok = sum(1 for r in results if r.sandbox.patch_applied and r.sandbox.exploit_passed)
    regr_ok = sum(1 for r in results if r.sandbox.patch_applied and r.sandbox.regression_passed)
    both_ok = sum(1 for r in results if r.sandbox.both_passed)

    rubric_scores = [r.judge.overall_score for r in results if r.judge is not None]
    avg_rubric = round(sum(rubric_scores) / len(rubric_scores), 2) if rubric_scores else None

    latencies = [r.generation_latency_ms for r in results if r.generation_latency_ms > 0]
    p50 = percentile(latencies, 50)
    p95 = percentile(latencies, 95)

    avg_cost = sum(r.estimated_cost_usd for r in results) / total
    est_1k = round(avg_cost * 1000.0, 4)

    return ModelBenchmarkSummary(
        model_name=model_name,
        total_tasks=len(results),
        exploit_blocked_pct=round((exploit_ok / total) * 100.0, 2),
        regression_pass_pct=round((regr_ok / total) * 100.0, 2),
        both_pass_pct=round((both_ok / total) * 100.0, 2),
        avg_rubric_score=avg_rubric,
        p50_latency_ms=p50,
        p95_latency_ms=p95,
        est_cost_per_1k_usd=est_1k,
        failure_counts=summarize_failures(results),
    )


def evaluate_model_on_split(
    model_cfg: BenchmarkModelConfig,
    tasks: list[TaskSpec],
    *,
    evaluator: TaskEvaluator,
    judge: JudgeScorer | None = None,
    max_repair_turns: int = 1,
    temperature: float = 0.0,
) -> tuple[ModelBenchmarkSummary, list[EvaluationResult]]:
    """Run one configured model across `tasks`, executing Docker verification and optional judging."""
    client = LLMClient(
        provider=model_cfg.provider,
        model=model_cfg.model_id,
        base_url=model_cfg.base_url,
        input_cost_per_1m=model_cfg.input_cost_per_1m,
        output_cost_per_1m=model_cfg.output_cost_per_1m,
        gpu_hourly_usd=model_cfg.gpu_hourly_usd,
    )
    generator = PatchGenerator(client=client, evaluator=evaluator)
    results: list[EvaluationResult] = []

    for task in tasks:
        assert task.task_dir is not None
        buggy_src = (task.task_dir / "app.py").read_text(encoding="utf-8")
        _, evals, _ = generator.generate_trajectory(
            task,
            candidate_index=0,
            max_turns=max_repair_turns,
            temperature=temperature,
        )
        final_ev = evals[-1]
        if final_ev.sandbox.both_passed and judge is not None:
            verdict = judge.score(task, buggy_src, final_ev.candidate_diff)
            final_ev.judge = verdict
            if not verdict.passes_threshold():
                final_ev.failure_mode = FailureMode.LOW_RUBRIC_SCORE
        results.append(final_ev)

    return _summarize_model_results(model_cfg.name, results), results


def run_three_way_benchmark(
    bench_cfg: BenchmarkConfig,
    *,
    judge: JudgeScorer | None = None,
    model_filter: list[str] | None = None,
    limit_tasks: int | None = None,
) -> list[ModelBenchmarkSummary]:
    """Run held-out benchmark across configured models and save Markdown + JSON reports."""
    tasks = load_tasks(split=bench_cfg.split)
    if limit_tasks is not None:
        tasks = tasks[:limit_tasks]

    evaluator = TaskEvaluator()
    summaries: list[ModelBenchmarkSummary] = []
    details: dict[str, dict] = {}

    for m_cfg in bench_cfg.models:
        if model_filter and m_cfg.name not in model_filter:
            continue
        summary, eval_results = evaluate_model_on_split(
            m_cfg,
            tasks,
            evaluator=evaluator,
            judge=judge,
            max_repair_turns=bench_cfg.max_repair_turns,
            temperature=bench_cfg.temperature,
        )
        summaries.append(summary)
        details[m_cfg.name] = {
            "category_failures": breakdown_by_category(eval_results),
            "per_task": [r.model_dump(mode="json") for r in eval_results],
        }

    save_benchmark_report(
        summaries,
        markdown_path=bench_cfg.output_markdown,
        json_path=bench_cfg.output_json,
        raw_details=details,
    )
    return summaries
