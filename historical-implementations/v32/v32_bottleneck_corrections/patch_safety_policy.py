"""RC-02 Fix: Safe Test-File Write Policy (`patch_safety_policy.py`).

Prevents model-generated edits to repository test files from colliding with held-out
SWE-bench `test_patch` diffs (the confirmed root cause of `scikit-learn__scikit-learn-10297`).

Design principles:
- Never alters SWE-bench evaluation fixtures or held-out `test_patch`.
- Explicit configurable policy (`PRODUCTION_ONLY_STRIP`, `PRODUCTION_ONLY_REJECT`, `ALLOW_TESTS`):
    * `PRODUCTION_ONLY_REJECT`: Rejects any patch touching test files and feeds a clear
      diagnostic back to Step 6 revision ("Do not modify test files; edit production source only").
    * `PRODUCTION_ONLY_STRIP`: Deterministically removes unrequested test-file hunks when valid
      production-file hunks exist (preserving the exact model production diff untouched),
      and rejects if ONLY test files were modified.
    * `ALLOW_TESTS`: Standard coding-agent mode when the user explicitly requests adding tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

_TEST_SEGMENTS = ("/tests/", "/testing/", "/test/")


def is_test_file_path(rel_path: str) -> bool:
    """Return True if *rel_path* is a repository test file."""
    norm = rel_path.strip().replace("\\", "/").lstrip("./")
    if norm.startswith(("a/", "b/")):
        norm = norm[2:]
    low = norm.lower()
    fname = low.rsplit("/", 1)[-1]
    if low.startswith(("tests/", "testing/", "test/", "test_")):
        return True
    if any(seg in f"/{low}" for seg in _TEST_SEGMENTS):
        return True
    return fname.startswith("test_") or fname.endswith("_test.py")


class TestFileWriteMode(StrEnum):
    PRODUCTION_ONLY_REJECT = "production_only_reject"
    PRODUCTION_ONLY_STRIP = "production_only_strip"
    ALLOW_TESTS = "allow_tests"


@dataclass(frozen=True, slots=True)
class PatchPolicyDecision:
    allowed: bool
    mode: TestFileWriteMode
    filtered_patch: str | None
    production_files: tuple[str, ...]
    blocked_test_files: tuple[str, ...]
    errors: tuple[str, ...]


def _split_diff_by_file(unified_diff: str) -> list[tuple[str, str]]:
    """Split a multi-file `git diff` into `(target_rel_path, file_diff_chunk)` pairs."""
    chunks: list[tuple[str, str]] = []
    current_lines: list[str] = []
    current_path: str = ""

    def _flush() -> None:
        if current_lines and current_path:
            chunks.append((current_path, "\n".join(current_lines) + "\n"))

    for ln in unified_diff.splitlines():
        if ln.startswith("diff --git "):
            _flush()
            current_lines = [ln]
            parts = ln.split()
            if len(parts) >= 4 and parts[3].startswith("b/"):
                current_path = parts[3][2:]
            else:
                current_path = ""
        else:
            if not current_lines and ln.startswith("--- "):
                current_lines = [ln]
            else:
                current_lines.append(ln)
            if ln.startswith("+++ b/"):
                current_path = ln[6:].strip()
    _flush()
    return chunks


class TestFileWritePolicy:
    """Enforces safe test-file write boundaries on model-generated patches."""

    def __init__(self, mode: TestFileWriteMode = TestFileWriteMode.PRODUCTION_ONLY_REJECT) -> None:
        self._mode = mode

    def evaluate_patch(self, unified_diff: str) -> PatchPolicyDecision:
        chunks = _split_diff_by_file(unified_diff)
        if not chunks:
            return PatchPolicyDecision(
                allowed=False,
                mode=self._mode,
                filtered_patch=None,
                production_files=(),
                blocked_test_files=(),
                errors=("Empty or unparseable unified diff",),
            )

        prod_chunks: list[tuple[str, str]] = []
        test_files: list[str] = []
        for fp, body in chunks:
            if is_test_file_path(fp):
                test_files.append(fp)
            else:
                prod_chunks.append((fp, body))

        prod_files = tuple(fp for fp, _ in prod_chunks)
        blocked_tests = tuple(test_files)

        if self._mode == TestFileWriteMode.ALLOW_TESTS or not blocked_tests:
            return PatchPolicyDecision(
                allowed=True,
                mode=self._mode,
                filtered_patch=unified_diff,
                production_files=prod_files,
                blocked_test_files=(),
                errors=(),
            )

        if self._mode == TestFileWriteMode.PRODUCTION_ONLY_REJECT:
            return PatchPolicyDecision(
                allowed=False,
                mode=self._mode,
                filtered_patch=None,
                production_files=prod_files,
                blocked_test_files=blocked_tests,
                errors=(
                    f"Test-file modification blocked by {self._mode.value} policy: "
                    f"{list(blocked_tests)}. Modify production source files only.",
                ),
            )

        # PRODUCTION_ONLY_STRIP
        if not prod_chunks:
            return PatchPolicyDecision(
                allowed=False,
                mode=self._mode,
                filtered_patch=None,
                production_files=(),
                blocked_test_files=blocked_tests,
                errors=(
                    f"Patch modified ONLY blocked test files {list(blocked_tests)} with zero production edits.",
                ),
            )
        filtered = "".join(body for _, body in prod_chunks)
        return PatchPolicyDecision(
            allowed=True,
            mode=self._mode,
            filtered_patch=filtered,
            production_files=prod_files,
            blocked_test_files=blocked_tests,
            errors=(),
        )
