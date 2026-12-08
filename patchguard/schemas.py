"""Core Pydantic schemas shared across evaluation, judge, RFT, and benchmarking."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, computed_field


class BugCategory(str, Enum):
    """Supported backend vulnerability and concurrency bug categories."""

    SQLI = "sqli"
    IDOR = "idor"
    RACE_CONDITION = "race_condition"
    MASS_ASSIGNMENT = "mass_assignment"
    PATH_TRAVERSAL = "path_traversal"
    AUTH_BYPASS = "auth_bypass"


class FailureMode(str, Enum):
    """Taxonomy of why a generated patch failed verification or quality gates."""

    NONE = "none"
    EMPTY_PATCH = "empty_patch"
    MALFORMED_DIFF = "malformed_diff"
    DISALLOWED_FILE_EDIT = "disallowed_file_edit"
    APPLY_FAILED = "apply_failed"
    HALLUCINATED_IMPORT = "hallucinated_import"
    SYNTAX_OR_RUNTIME_CRASH = "syntax_or_runtime_crash"
    BROKE_FUNCTIONAL_TEST = "broke_functional_test"
    PARTIAL_FIX_BYPASSABLE = "partial_fix_bypassable"
    BOTH_SUITES_FAILED = "both_suites_failed"
    TIMEOUT = "timeout"
    LOW_RUBRIC_SCORE = "low_rubric_score"


class TaskSpec(BaseModel):
    """Metadata describing a self-contained backend bug task."""

    task_id: str
    split: Literal["train", "eval"]
    category: BugCategory
    cwe: str
    title: str
    description: str
    target_files: list[str] = Field(default_factory=lambda: ["app.py"])
    task_dir: Path | None = Field(default=None, exclude=True)

    @property
    def exploit_test_rel(self) -> str:
        return "tests/test_exploit.py"

    @property
    def regression_test_rel(self) -> str:
        return "tests/test_regression.py"


class SandboxRunResult(BaseModel):
    """Outcome of running git apply + dual pytest suites in an isolated container."""

    task_id: str
    patch_applied: bool
    apply_error: str = ""
    exploit_passed: bool = False
    regression_passed: bool = False
    exploit_output: str = ""
    regression_output: str = ""
    timed_out: bool = False
    duration_ms: float = 0.0
    exit_code_exploit: int = -1
    exit_code_regression: int = -1

    @computed_field
    @property
    def both_passed(self) -> bool:
        return self.patch_applied and self.exploit_passed and self.regression_passed


class JudgeVerdict(BaseModel):
    """Strict structured LLM-as-a-Judge rubric verdict."""

    root_cause_fix: int = Field(ge=1, le=5, description="1-5 score for fixing the root vulnerability")
    patch_minimality: int = Field(ge=1, le=5, description="1-5 score for surgical, minimal diff")
    no_new_vulnerability: Literal["Pass", "Fail"] = Field(
        description="Pass if no new security/concurrency regressions or side effects introduced"
    )
    reasoning: str = Field(min_length=5, max_length=1000)

    @computed_field
    @property
    def overall_score(self) -> float:
        """Average of the two 1-5 rubric scores, penalized to 0.0 if safety check fails."""
        if self.no_new_vulnerability == "Fail":
            return 0.0
        return round((self.root_cause_fix + self.patch_minimality) / 2.0, 2)

    def passes_threshold(self, min_score: float = 4.0) -> bool:
        return self.no_new_vulnerability == "Pass" and self.overall_score >= min_score


class EvaluationResult(BaseModel):
    """Combined sandbox execution, failure taxonomy, and optional judge verdict."""

    task_id: str
    split: str
    category: BugCategory
    candidate_diff: str
    sandbox: SandboxRunResult
    failure_mode: FailureMode = FailureMode.NONE
    judge: JudgeVerdict | None = None
    generation_latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0


class RepairTurn(BaseModel):
    """One attempt inside a multi-turn traceback repair trajectory."""

    turn_index: int
    raw_response: str
    extracted_diff: str
    sandbox: SandboxRunResult
    failure_mode: FailureMode


class Trajectory(BaseModel):
    """Complete multi-turn rollout for a single candidate on a training task."""

    task_id: str
    candidate_index: int
    turns: list[RepairTurn] = Field(default_factory=list)
    final_diff: str = ""
    accepted: bool = False
    judge: JudgeVerdict | None = None
    rejection_reason: str = ""


class ModelBenchmarkSummary(BaseModel):
    """Aggregated benchmark metrics for one model on the held-out split."""

    model_name: str
    total_tasks: int
    exploit_blocked_pct: float
    regression_pass_pct: float
    both_pass_pct: float
    avg_rubric_score: float | None = None
    p50_latency_ms: float
    p95_latency_ms: float
    est_cost_per_1k_usd: float
    failure_counts: dict[str, int] = Field(default_factory=dict)
