"""Utilities for extracting, sanitizing, and validating unified diffs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_FENCE_RE = re.compile(r"```(?:diff|patch|udiff)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_DIFF_HEADER_RE = re.compile(r"^(?:diff --git |---\s+\S+)", re.MULTILINE)


class DiffValidationError(ValueError):
    """Raised when a candidate diff is malformed or modifies forbidden paths."""

    def __init__(self, reason: str, code: str = "malformed_diff") -> None:
        super().__init__(reason)
        self.code = code


@dataclass(frozen=True)
class DiffStats:
    """Line-level change summary for a unified diff."""

    files: tuple[str, ...]
    added_lines: int
    removed_lines: int

    @property
    def total_changed_lines(self) -> int:
        return self.added_lines + self.removed_lines


def extract_unified_diff(raw_text: str) -> str:
    """Extract a unified diff from raw model output or fenced code blocks."""
    text = raw_text.strip()
    if not text:
        return ""

    fence_matches = _FENCE_RE.findall(text)
    if fence_matches:
        # Prefer the fenced block that looks most like a unified diff
        for block in fence_matches:
            if "--- " in block and "+++ " in block and "@@ " in block:
                text = block.strip()
                break
        else:
            text = fence_matches[0].strip()

    match = _DIFF_HEADER_RE.search(text)
    if match:
        text = text[match.start() :].strip()

    if text and not text.endswith("\n"):
        text += "\n"
    return text


def _normalize_patch_path(raw_path: str) -> str:
    path = raw_path.strip().split("\t")[0].strip()
    if path in {"/dev/null", "dev/null"}:
        return "/dev/null"
    if path.startswith(("a/", "b/")):
        path = path[2:]
    return path


def parse_touched_files(diff_text: str) -> list[str]:
    """Return normalized file paths touched by `---` / `+++` / `diff --git` headers."""
    touched: list[str] = []
    seen: set[str] = set()

    for line in diff_text.splitlines():
        if line.startswith(("+++ ", "--- ")):
            candidate = _normalize_patch_path(line[4:])
            if candidate == "/dev/null":
                continue
            if candidate not in seen:
                seen.add(candidate)
                touched.append(candidate)
        elif line.startswith("diff --git "):
            parts = line.split()
            if len(parts) >= 4:
                for raw in (parts[2], parts[3]):
                    candidate = _normalize_patch_path(raw)
                    if candidate != "/dev/null" and candidate not in seen:
                        seen.add(candidate)
                        touched.append(candidate)

    return touched


def validate_diff_targets(diff_text: str, allowed_files: list[str]) -> DiffStats:
    """Validate unified diff syntax and ensure only allowed workspace files are modified."""
    if not diff_text.strip():
        raise DiffValidationError("Diff is empty", code="empty_patch")

    has_old = any(line.startswith("--- ") for line in diff_text.splitlines())
    has_new = any(line.startswith("+++ ") for line in diff_text.splitlines())
    has_hunk = any(line.startswith("@@ ") for line in diff_text.splitlines())
    if not (has_old and has_new and has_hunk):
        raise DiffValidationError(
            "Missing standard unified diff headers (--- / +++ / @@)",
            code="malformed_diff",
        )

    touched = parse_touched_files(diff_text)
    if not touched:
        raise DiffValidationError("No target files found in diff headers", code="malformed_diff")

    allowed_set = {Path(f).as_posix() for f in allowed_files}
    for rel in touched:
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts or rel.startswith("/"):
            raise DiffValidationError(f"Unsafe path in diff: {rel}", code="disallowed_file_edit")
        if rel not in allowed_set:
            raise DiffValidationError(
                f"Diff edits disallowed path '{rel}' (allowed: {sorted(allowed_set)})",
                code="disallowed_file_edit",
            )

    added = 0
    removed = 0
    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++ "):
            added += 1
        elif line.startswith("-") and not line.startswith("--- "):
            removed += 1

    return DiffStats(files=tuple(touched), added_lines=added, removed_lines=removed)
