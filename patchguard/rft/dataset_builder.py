"""Execution-verified rejection-sampling dataset factory (RFT)."""

from __future__ import annotations

import json
from pathlib import Path

from patchguard.config import RFTConfig
from patchguard.harness import TaskEvaluator, load_tasks
from patchguard.judge import JudgeScorer
from patchguard.rft.generator import PatchGenerator, build_initial_prompt
from patchguard.rft.llm_client import LLMClient
from patchguard.schemas import FailureMode, TaskSpec, Trajectory


def format_sft_example(
    task: TaskSpec,
    buggy_source: str,
    trajectory: Trajectory,
    final_messages: list[dict[str, str]],
) -> dict:
    """Format an accepted trajectory as a clean SFT/RFT training record.

    Includes both single-turn prompt->clean_diff and multi-turn repair context if repairs occurred.
    """
    clean_diff_block = f"```diff\n{trajectory.final_diff.strip()}\n```"
    base_messages = build_initial_prompt(task, buggy_source)
    sft_messages = [*base_messages, {"role": "assistant", "content": clean_diff_block}]

    return {
        "task_id": task.task_id,
        "category": task.category.value,
        "cwe": task.cwe,
        "turns_used": len(trajectory.turns),
        "rubric_score": trajectory.judge.overall_score if trajectory.judge else None,
        "root_cause_fix": trajectory.judge.root_cause_fix if trajectory.judge else None,
        "patch_minimality": trajectory.judge.patch_minimality if trajectory.judge else None,
        "messages": sft_messages,
        "repair_trace_messages": final_messages,
        "clean_diff": trajectory.final_diff,
    }


class RejectionSamplingFactory:
    """Samples k candidate trajectories per training task and keeps only verified, high-rubric fixes."""

    def __init__(
        self,
        config: RFTConfig,
        generator: PatchGenerator,
        judge: JudgeScorer,
    ) -> None:
        self.config = config
        self.generator = generator
        self.judge = judge

    @classmethod
    def from_configs(cls, rft_config: RFTConfig, judge: JudgeScorer) -> RejectionSamplingFactory:
        client = LLMClient(
            provider=rft_config.teacher_provider,
            model=rft_config.teacher_model,
            base_url=rft_config.base_url,
        )
        evaluator = TaskEvaluator()
        generator = PatchGenerator(client=client, evaluator=evaluator)
        return cls(config=rft_config, generator=generator, judge=judge)

    def run(
        self,
        tasks: list[TaskSpec] | None = None,
        *,
        limit_tasks: int | None = None,
    ) -> tuple[list[dict], list[Trajectory]]:
        """Generate rollouts, filter by Docker tests + Judge rubric, and write JSONL outputs."""
        selected = tasks if tasks is not None else load_tasks(split=self.config.split)
        if limit_tasks is not None:
            selected = selected[:limit_tasks]

        verified_records: list[dict] = []
        all_trajectories: list[Trajectory] = []

        for task in selected:
            assert task.task_dir is not None
            buggy_source = (task.task_dir / "app.py").read_text(encoding="utf-8")

            for cand_idx in range(self.config.candidates_per_task):
                traj, _, final_messages = self.generator.generate_trajectory(
                    task,
                    candidate_index=cand_idx,
                    max_turns=self.config.max_repair_turns,
                    temperature=self.config.temperature,
                )

                if traj.accepted:
                    verdict = self.judge.score(task, buggy_source, traj.final_diff)
                    traj.judge = verdict
                    if verdict.passes_threshold(self.config.min_rubric_score):
                        verified_records.append(
                            format_sft_example(task, buggy_source, traj, final_messages)
                        )
                    else:
                        traj.accepted = False
                        traj.rejection_reason = FailureMode.LOW_RUBRIC_SCORE.value

                all_trajectories.append(traj)

        self._write_jsonl(self.config.output_jsonl, verified_records)
        self._write_jsonl(
            self.config.trajectories_jsonl,
            [t.model_dump(mode="json") for t in all_trajectories],
        )
        return verified_records, all_trajectories

    @staticmethod
    def _write_jsonl(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
