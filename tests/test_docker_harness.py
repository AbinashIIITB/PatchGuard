"""Integration test exercising real Docker --network=none sandbox execution."""

from patchguard.harness import TaskEvaluator, load_tasks
from patchguard.schemas import FailureMode


def test_docker_sandbox_unpatched_golden_and_broken_patch():
    tasks = {t.task_id: t for t in load_tasks("train")}
    task = tasks["sqli_01_user_search_like"]
    assert task.task_dir is not None

    evaluator = TaskEvaluator()

    # 1. Unpatched baseline: exploit fails, regression passes
    base = evaluator.evaluate_baseline_unpatched(task)
    assert base.patch_applied is True
    assert base.exploit_passed is False
    assert base.regression_passed is True

    # 2. Golden reference patch: both suites pass
    ref_patch = (task.task_dir / "reference.patch").read_text(encoding="utf-8")
    good = evaluator.evaluate_patch(task, ref_patch, already_extracted=True)
    assert good.sandbox.both_passed is True
    assert good.failure_mode == FailureMode.NONE

    # 3. Attempting to tamper with test files is blocked before container execution
    tamper = evaluator.evaluate_patch(
        task,
        "--- a/tests/test_exploit.py\n+++ b/tests/test_exploit.py\n@@ -1 +1 @@\n-x\n+y\n",
    )
    assert tamper.sandbox.patch_applied is False
    assert tamper.failure_mode == FailureMode.DISALLOWED_FILE_EDIT
