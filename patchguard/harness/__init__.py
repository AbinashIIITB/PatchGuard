"""Sandboxed Docker evaluation harness for PatchGuard."""

from patchguard.harness.diff_utils import (
    DiffValidationError,
    extract_unified_diff,
    validate_diff_targets,
)
from patchguard.harness.docker_runner import DockerSandboxRunner
from patchguard.harness.evaluator import TaskEvaluator, load_task_spec, load_tasks

__all__ = [
    "DiffValidationError",
    "DockerSandboxRunner",
    "TaskEvaluator",
    "extract_unified_diff",
    "load_task_spec",
    "load_tasks",
    "validate_diff_targets",
]
