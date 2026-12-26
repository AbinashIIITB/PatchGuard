"""Unified CLI entrypoint for PatchGuard."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from rich.console import Console

from patchguard.benchmark import format_benchmark_markdown, run_three_way_benchmark
from patchguard.config import load_benchmark_config, load_judge_config, load_rft_config
from patchguard.harness import TaskEvaluator, load_tasks
from patchguard.judge import JudgeScorer
from patchguard.rft import RejectionSamplingFactory
from patchguard.serving import launch_vllm_server, run_load_test
from patchguard.training.merge_adapter import merge_lora_adapter
from patchguard.training.train_qlora import load_qlora_config, run_qlora_training

console = Console()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="patchguard", description="PatchGuard CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval-patch", help="Evaluate a unified diff file on a task in Docker")
    p_eval.add_argument("--task-id", required=True)
    p_eval.add_argument("--patch-file", type=Path, required=True)

    p_rft = sub.add_parser("rft", help="Run rejection-sampled dataset generation on training split")
    p_rft.add_argument("--config", type=Path, default=None)
    p_rft.add_argument("--judge-config", type=Path, default=None)
    p_rft.add_argument("--limit-tasks", type=int, default=None)

    p_train = sub.add_parser("train", help="Run 4-bit QLoRA fine-tuning via TRL SFTTrainer")
    p_train.add_argument("--config", type=Path, default=None)
    p_train.add_argument("--dry-run", action="store_true")

    p_merge = sub.add_parser("merge", help="Merge LoRA adapter weights for vLLM serving")
    p_merge.add_argument("--config", type=Path, default=None)

    p_serve = sub.add_parser("serve", help="Launch vLLM OpenAI-compatible server")
    p_serve.add_argument("--model", required=True)
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.add_argument("--served-model-name", default=None)

    p_load = sub.add_parser("load-test", help="Measure vLLM P50/P95 latency, throughput, and $/1k runs")
    p_load.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    p_load.add_argument("--model", required=True)
    p_load.add_argument("--requests", type=int, default=20)
    p_load.add_argument("--concurrency", type=int, default=4)
    p_load.add_argument("--gpu-hourly-usd", type=float, default=0.79)

    p_bench = sub.add_parser("benchmark", help="Run 3-way held-out evaluation benchmark")
    p_bench.add_argument("--config", type=Path, default=None)
    p_bench.add_argument("--judge-config", type=Path, default=None)
    p_bench.add_argument("--no-judge", action="store_true")
    p_bench.add_argument("--limit-tasks", type=int, default=None)
    p_bench.add_argument("--model", action="append", default=None, help="Filter by model display name")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "eval-patch":
        tasks = {t.task_id: t for t in load_tasks("all")}
        task = tasks.get(args.task_id)
        if task is None:
            console.print(f"[red]Unknown task_id:[/red] {args.task_id}")
            return 1
        diff_text = args.patch_file.read_text(encoding="utf-8")
        res = TaskEvaluator().evaluate_patch(task, diff_text)
        console.print(res.model_dump_json(indent=2))
        return 0 if res.sandbox.both_passed else 1

    if args.command == "rft":
        rft_cfg = load_rft_config(args.config)
        judge = JudgeScorer(load_judge_config(args.judge_config))
        factory = RejectionSamplingFactory.from_configs(rft_cfg, judge)
        verified, trajs = factory.run(limit_tasks=args.limit_tasks)
        console.print(
            f"[green]RFT complete:[/green] {len(verified)} verified examples from {len(trajs)} trajectories."
        )
        return 0

    if args.command == "train":
        cfg = load_qlora_config(args.config)
        run_qlora_training(cfg, dry_run=args.dry_run)
        return 0

    if args.command == "merge":
        cfg = load_qlora_config(args.config)
        merge_lora_adapter(
            base_model=cfg.base_model,
            adapter_dir=cfg.output_dir,
            merged_dir=cfg.merged_dir,
        )
        return 0

    if args.command == "serve":
        return launch_vllm_server(
            model=args.model,
            port=args.port,
            served_model_name=args.served_model_name,
        )

    if args.command == "load-test":
        summary = asyncio.run(
            run_load_test(
                base_url=args.base_url,
                model=args.model,
                num_requests=args.requests,
                concurrency=args.concurrency,
                gpu_hourly_usd=args.gpu_hourly_usd,
            )
        )
        console.print(summary)
        return 0

    if args.command == "benchmark":
        bench_cfg = load_benchmark_config(args.config)
        judge = None if args.no_judge else JudgeScorer(load_judge_config(args.judge_config))
        summaries = run_three_way_benchmark(
            bench_cfg,
            judge=judge,
            model_filter=args.model,
            limit_tasks=args.limit_tasks,
        )
        console.print(format_benchmark_markdown(summaries))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
