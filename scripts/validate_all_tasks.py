#!/usr/bin/env python3
"""Validate every PatchGuard task inside the isolated Docker sandbox.

For each task, verifies:
1. Unpatched baseline: exploit test FAILS and regression test PASSES.
2. Reference patch (`reference.patch`): patch applies cleanly and BOTH suites PASS.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from patchguard.harness import TaskEvaluator, load_tasks

console = Console()


def build_manifest(tasks_root: Path | None = None) -> Path:
    tasks = load_tasks(split="all", tasks_root=tasks_root)
    manifest_path = (tasks_root or Path("tasks")) / "manifest.json"
    entries = [
        {
            "task_id": t.task_id,
            "split": t.split,
            "category": t.category.value,
            "cwe": t.cwe,
            "title": t.title,
            "target_files": t.target_files,
        }
        for t in tasks
    ]
    manifest_path.write_text(json.dumps({"total": len(entries), "tasks": entries}, indent=2) + "\n")
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate all PatchGuard tasks in Docker sandbox")
    parser.add_argument("--split", choices=["train", "eval", "all"], default="all")
    parser.add_argument("--task-id", default=None, help="Optional single task_id to validate")
    parser.add_argument("--write-manifest", action="store_true", help="Update tasks/manifest.json")
    args = parser.parse_args()

    if args.write_manifest:
        mpath = build_manifest()
        console.print(f"[cyan]Updated manifest:[/cyan] {mpath}")

    tasks = load_tasks(split=args.split)
    if args.task_id:
        tasks = [t for t in tasks if t.task_id == args.task_id]
        if not tasks:
            console.print(f"[red]Task not found:[/red] {args.task_id}")
            return 1

    evaluator = TaskEvaluator()
    table = Table(title=f"PatchGuard Sandbox Integrity Check ({len(tasks)} tasks)")
    table.add_column("Task ID", style="bold")
    table.add_column("Split")
    table.add_column("Category")
    table.add_column("Buggy Exploit (expect FAIL)")
    table.add_column("Buggy Regr (expect PASS)")
    table.add_column("Patched Both (expect PASS)")
    table.add_column("Status")

    failures = 0
    for task in tasks:
        assert task.task_dir is not None
        base = evaluator.evaluate_baseline_unpatched(task)
        ref_patch = (task.task_dir / "reference.patch").read_text(encoding="utf-8")
        patched = evaluator.evaluate_patch(task, ref_patch, already_extracted=True)

        ok = (not base.exploit_passed) and base.regression_passed and patched.sandbox.both_passed
        if not ok:
            failures += 1

        table.add_row(
            task.task_id,
            task.split,
            task.category.value,
            "[green]FAIL[/green]" if not base.exploit_passed else "[red]PASS (BAD)[/red]",
            "[green]PASS[/green]" if base.regression_passed else "[red]FAIL (BAD)[/red]",
            "[green]PASS[/green]" if patched.sandbox.both_passed else f"[red]{patched.failure_mode.value}[/red]",
            "[green]OK[/green]" if ok else "[red]INVALID[/red]",
        )
        if not ok:
            console.print(f"\n[red]--- Failure details for {task.task_id} ---[/red]")
            console.print("Base exploit:", base.exploit_output[-800:])
            console.print("Base regression:", base.regression_output[-800:])
            console.print("Patched apply err:", patched.sandbox.apply_error)
            console.print("Patched exploit:", patched.sandbox.exploit_output[-800:])
            console.print("Patched regression:", patched.sandbox.regression_output[-800:])

    console.print(table)
    console.print(f"\nValidated {len(tasks)} tasks: {len(tasks) - failures} passed, {failures} failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
