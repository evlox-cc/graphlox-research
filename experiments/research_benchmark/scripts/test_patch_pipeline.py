"""Deterministic unit tests for the Phase 6 patch-processing pipeline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ollama_eval_runner import (
    apply_patch_in_isolated_worktree,
    extract_unified_diff,
    validate_unified_diff,
)


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
    (root / "hello.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "hello.py"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "init"], check=True, capture_output=True)


def test_extract_validate_and_apply_valid_patch(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    raw = (
        "Here is the fix:\r\n"
        "```diff\r\n"
        "diff --git a/hello.py b/hello.py\r\n"
        "--- a/hello.py\r\n"
        "+++ b/hello.py\r\n"
        "@@ -1,2 +1,2 @@\r\n"
        " def greet():\r\n"
        "-    return 'hi'\r\n"
        "+    return 'hello'\r\n"
        "```\r\n"
    )
    patch, note = extract_unified_diff(raw)
    assert patch is not None and note == "extracted_via_fenced_block"
    assert "\r" not in patch and patch.endswith("\n")

    ok, errs = validate_unified_diff(patch)
    assert ok is True and errs == []

    res = apply_patch_in_isolated_worktree(tmp_path, patch)
    assert res["check_exit_code"] == 0
    assert res["apply_exit_code"] == 0
    assert res["applied"] is True
    assert res["modified_files"] == ["hello.py"]
    # Original repo must remain untouched
    assert (tmp_path / "hello.py").read_text(encoding="utf-8") == "def greet():\n    return 'hi'\n"


def test_extraction_validation_and_application_failures_separated(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)

    # 1. Extraction failure
    patch_none, _ = extract_unified_diff("I think you should edit hello.py.")
    assert patch_none is None

    # 2. Validation failure (wrong hunk line count)
    bad_hunk = (
        "--- a/hello.py\n"
        "+++ b/hello.py\n"
        "@@ -1,5 +1,5 @@\n"
        " def greet():\n"
        "-    return 'hi'\n"
        "+    return 'hello'\n"
    )
    ok, errs = validate_unified_diff(bad_hunk)
    assert ok is False and any("count mismatch" in e for e in errs)

    # 3. Valid syntax but unapplicable context -> application failure
    wrong_ctx = (
        "--- a/hello.py\n"
        "+++ b/hello.py\n"
        "@@ -1,2 +1,2 @@\n"
        " def nonexistent():\n"
        "-    return 'wrong'\n"
        "+    return 'fixed'\n"
    )
    ok2, errs2 = validate_unified_diff(wrong_ctx)
    assert ok2 is True and errs2 == []
    app_res = apply_patch_in_isolated_worktree(tmp_path, wrong_ctx)
    assert app_res["check_exit_code"] != 0
    assert app_res["applied"] is False
