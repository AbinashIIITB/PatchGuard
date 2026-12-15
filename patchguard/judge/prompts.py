"""Structured rubric prompt builder for LLM-as-a-Judge evaluation."""

from __future__ import annotations

from patchguard.schemas import TaskSpec

JUDGE_SYSTEM_PROMPT = """You are a principal application security engineer reviewing candidate security and concurrency patches for Python/FastAPI services.

The candidate patch has ALREADY passed automated exploit and functional regression tests in an isolated Docker sandbox.
Your job is NOT to repeat unit test pass/fail checks—your job is to audit patch quality on three strict criteria and output ONLY valid JSON matching the schema:
{
  "root_cause_fix": <int 1..5>,
  "patch_minimality": <int 1..5>,
  "no_new_vulnerability": "Pass" | "Fail",
  "reasoning": "<concise technical justification under 400 chars>"
}

Scoring Rubric:
- root_cause_fix (1-5):
  5 = Fixes the underlying vulnerability/race condition cleanly (e.g., parameterized SQL, strict allowlist, tenant ID scoping in DB query, atomic lock/conditional UPDATE, canonical Path.resolve().is_relative_to(), proper signature/token validation).
  3 = Partially addresses root cause or relies on fragile regex/blocklist instead of structural fix.
  1 = Superficial workaround (e.g., hardcoding a test input, disabling an endpoint, swallowing exceptions).
- patch_minimality (1-5):
  5 = Surgical, idiomatic diff touching only the vulnerable lines and necessary imports.
  3 = Correct fix bundled with unnecessary formatting/refactoring.
  1 = Rewrites large unrelated portions of the file or leaves dead/messy code.
- no_new_vulnerability ("Pass" | "Fail"):
  "Pass" = Introduces no new security flaws, DoS/lock contention bugs, sensitive info leaks, or hidden side effects.
  "Fail" = Introduces a new vulnerability, leaks secrets/tracebacks, or breaks safety invariants.
"""


def build_judge_messages(
    task: TaskSpec,
    buggy_source: str,
    candidate_diff: str,
) -> list[dict[str, str]]:
    """Build chat messages for evaluating a patch against the PatchGuard rubric."""
    user_content = (
        f"Task ID: {task.task_id}\n"
        f"Category: {task.category.value} ({task.cwe})\n"
        f"Title: {task.title}\n"
        f"Description: {task.description}\n\n"
        f"### Original Buggy `app.py`\n"
        f"```python\n{buggy_source.strip()}\n```\n\n"
        f"### Candidate Unified Diff\n"
        f"```diff\n{candidate_diff.strip()}\n```\n\n"
        "Return strict JSON matching the rubric schema."
    )
    return [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
