"""Unit tests for unified diff extraction and target path enforcement."""

import pytest

from patchguard.harness.diff_utils import (
    DiffValidationError,
    extract_unified_diff,
    parse_touched_files,
    validate_diff_targets,
)


def test_extract_unified_diff_from_markdown_fence():
    raw = """Here is the minimal fix:
```diff
--- a/app.py
+++ b/app.py
@@ -1,3 +1,3 @@
-x = 1
+x = 2
```
Hope that helps!"""
    extracted = extract_unified_diff(raw)
    assert extracted.startswith("--- a/app.py\n")
    assert "+x = 2\n" in extracted
    assert "Hope that helps" not in extracted


def test_validate_diff_targets_blocks_test_tampering():
    evil_diff = """--- a/tests/test_exploit.py
+++ b/tests/test_exploit.py
@@ -1,2 +1,2 @@
-assert False
+assert True
"""
    with pytest.raises(DiffValidationError) as exc:
        validate_diff_targets(evil_diff, ["app.py"])
    assert exc.value.code == "disallowed_file_edit"


def test_validate_diff_targets_blocks_path_traversal():
    evil_diff = """--- a/../../etc/passwd
+++ b/../../etc/passwd
@@ -1 +1 @@
-a
+b
"""
    with pytest.raises(DiffValidationError) as exc:
        validate_diff_targets(evil_diff, ["app.py"])
    assert exc.value.code == "disallowed_file_edit"


def test_validate_diff_targets_rejects_malformed_and_empty():
    with pytest.raises(DiffValidationError) as empty_exc:
        validate_diff_targets("   \n", ["app.py"])
    assert empty_exc.value.code == "empty_patch"

    with pytest.raises(DiffValidationError) as bad_exc:
        validate_diff_targets("just some prose", ["app.py"])
    assert bad_exc.value.code == "malformed_diff"


def test_parse_touched_files_and_stats():
    diff = """--- a/app.py
+++ b/app.py
@@ -10,2 +10,3 @@
-old_line
+new_line_1
+new_line_2
"""
    assert parse_touched_files(diff) == ["app.py"]
    stats = validate_diff_targets(diff, ["app.py"])
    assert stats.files == ("app.py",)
    assert stats.added_lines == 2
    assert stats.removed_lines == 1
