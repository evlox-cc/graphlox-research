"""Strict unified-diff validation and isolated worktree application (Pre-Phase-4 Stages 3–4).

Guarantees:
- Never silently repairs a malformed or truncated model patch.
- Prevents repository path traversal (``..`` components or absolute target paths).
- Separates extraction errors, structural validation errors, and ``git apply`` failures.
- Applies patches strictly inside disposable detached ``git worktree`` directories with
  guaranteed ``finally`` cleanup so the source repository is never contaminated.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchValidationStatus(StrEnum):
    """Explicit structural validation classification for an extracted unified diff."""

    VALID = "valid"
    EMPTY = "empty"
    MALFORMED_HEADERS = "malformed_headers"
    TRUNCATED = "truncated"
    PATH_TRAVERSAL = "path_traversal"
    INVALID_PATH = "invalid_path"
    DUPLICATE_FILE_OP = "duplicate_file_op"
    INVALID_HUNK = "invalid_hunk"


@dataclass(frozen=True, slots=True)
class PatchValidationResult:
    """Audit result of validating an extracted unified diff before application."""

    status: PatchValidationStatus
    valid: bool
    target_files: tuple[str, ...]
    new_files: tuple[str, ...]
    deleted_files: tuple[str, ...]
    duplicate_files: tuple[str, ...]
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    patch_sha256: str


@dataclass(frozen=True, slots=True)
class PatchApplyResult:
    """Complete auditable record of an isolated worktree ``git apply`` attempt."""

    applied: bool
    validation: PatchValidationResult
    command: tuple[str, ...]
    exit_code: int | None
    stdout: str
    stderr: str
    working_directory: str
    repo_head: str
    timestamp_utc: str
    timed_out: bool
    error_classification: str | None


def _normalize_diff_path(raw: str) -> str:
    cleaned = raw.strip().split("\t", 1)[0].strip()
    if cleaned == "/dev/null":
        return "/dev/null"
    if cleaned.startswith(("a/", "b/")):
        cleaned = cleaned[2:]
    return cleaned


def _check_safe_repo_path(path_str: str) -> tuple[PatchValidationStatus | None, str | None]:
    if path_str == "/dev/null":
        return None, None
    if not path_str or "\x00" in path_str:
        return PatchValidationStatus.INVALID_PATH, f"Empty or NUL-containing path: {path_str!r}"
    if path_str.startswith("/") or path_str.startswith("\\") or re.match(r"^[A-Za-z]:", path_str):
        return PatchValidationStatus.PATH_TRAVERSAL, f"Absolute target path rejected: {path_str!r}"
    parts = path_str.replace("\\", "/").split("/")
    if any(p == ".." for p in parts):
        return PatchValidationStatus.PATH_TRAVERSAL, f"Path traversal component '..' rejected: {path_str!r}"
    return None, None


def validate_unified_diff(patch_text: str) -> PatchValidationResult:
    """Validate unified diff structure strictly without ever mutating or repairing it."""
    digest = hashlib.sha256((patch_text or "").encode("utf-8")).hexdigest()
    if not patch_text or not patch_text.strip():
        return PatchValidationResult(
            status=PatchValidationStatus.EMPTY,
            valid=False,
            target_files=(),
            new_files=(),
            deleted_files=(),
            duplicate_files=(),
            errors=("Empty patch text",),
            warnings=(),
            patch_sha256=digest,
        )

    lines = patch_text.splitlines()
    errors: list[str] = []
    warnings: list[str] = []
    target_files: list[str] = []
    new_files: list[str] = []
    deleted_files: list[str] = []
    duplicate_files: list[str] = []
    seen_targets: set[str] = set()

    first_status: PatchValidationStatus | None = None

    def _fail(st: PatchValidationStatus, msg: str) -> None:
        nonlocal first_status
        if first_status is None:
            first_status = st
        errors.append(msg)

    i = 0
    n = len(lines)
    found_any_file = False
    found_any_hunk = False

    while i < n:
        line = lines[i]
        if line.startswith("--- "):
            if i + 1 >= n or not lines[i + 1].startswith("+++ "):
                _fail(PatchValidationStatus.MALFORMED_HEADERS, f"Line {i + 1}: '---' missing matching '+++' header")
                i += 1
                continue
            old_p = _normalize_diff_path(line[4:])
            new_p = _normalize_diff_path(lines[i + 1][4:])
            found_any_file = True

            for p_raw in (old_p, new_p):
                st, msg = _check_safe_repo_path(p_raw)
                if st is not None and msg is not None:
                    _fail(st, msg)

            effective = new_p if new_p != "/dev/null" else old_p
            if effective != "/dev/null":
                if effective in seen_targets:
                    duplicate_files.append(effective)
                    _fail(PatchValidationStatus.DUPLICATE_FILE_OP, f"Duplicate file operation on {effective!r}")
                else:
                    seen_targets.add(effective)
                    target_files.append(effective)
                if old_p == "/dev/null" and new_p != "/dev/null":
                    new_files.append(new_p)
                elif new_p == "/dev/null" and old_p != "/dev/null":
                    deleted_files.append(old_p)

            i += 2
            # Parse one or more hunks for this file
            file_hunks = 0
            while i < n and not lines[i].startswith(("diff --git ", "--- ")):
                hline = lines[i]
                if hline.startswith("@@ "):
                    m = _HUNK_HEADER_RE.match(hline)
                    if not m:
                        _fail(PatchValidationStatus.INVALID_HUNK, f"Line {i + 1}: malformed hunk header {hline!r}")
                        i += 1
                        continue
                    old_cnt = int(m.group(2)) if m.group(2) is not None else 1
                    new_cnt = int(m.group(4)) if m.group(4) is not None else 1
                    file_hunks += 1
                    found_any_hunk = True
                    i += 1

                    seen_old = 0
                    seen_new = 0
                    while i < n and not lines[i].startswith(("@@ ", "diff --git ", "--- ")):
                        bl = lines[i]
                        if bl.startswith("\\ No newline at end of file"):
                            i += 1
                            continue
                        if bl.startswith(" "):
                            seen_old += 1
                            seen_new += 1
                        elif bl.startswith("-"):
                            seen_old += 1
                        elif bl.startswith("+"):
                            seen_new += 1
                        elif bl == "":
                            # Empty trailing line outside hunk counts if hunk not finished
                            if seen_old < old_cnt or seen_new < new_cnt:
                                seen_old += 1
                                seen_new += 1
                        else:
                            _fail(
                                PatchValidationStatus.INVALID_HUNK,
                                f"Line {i + 1}: unexpected line prefix inside hunk: {bl[:40]!r}",
                            )
                        i += 1

                    if seen_old < old_cnt or seen_new < new_cnt:
                        _fail(
                            PatchValidationStatus.TRUNCATED,
                            f"Truncated hunk for {effective}: expected -{old_cnt}/+{new_cnt}, got -{seen_old}/+{seen_new}",
                        )
                    elif seen_old > old_cnt or seen_new > new_cnt:
                        _fail(
                            PatchValidationStatus.INVALID_HUNK,
                            f"Hunk line count mismatch for {effective}: header -{old_cnt}/+{new_cnt}, body -{seen_old}/+{seen_new}",
                        )
                else:
                    i += 1

            if file_hunks == 0:
                _fail(PatchValidationStatus.TRUNCATED, f"File header for {effective} has no diff hunks")
            continue
        i += 1

    if not found_any_file or not found_any_hunk:
        _fail(
            PatchValidationStatus.MALFORMED_HEADERS,
            "Patch does not contain valid '---'/'+++' file headers and '@@' hunks",
        )

    valid = first_status is None and not errors
    return PatchValidationResult(
        status=PatchValidationStatus.VALID if valid else (first_status or PatchValidationStatus.MALFORMED_HEADERS),
        valid=valid,
        target_files=tuple(target_files),
        new_files=tuple(new_files),
        deleted_files=tuple(deleted_files),
        duplicate_files=tuple(duplicate_files),
        errors=tuple(errors),
        warnings=tuple(warnings),
        patch_sha256=digest,
    )


def apply_patch_in_isolated_worktree(
    *,
    repo_root: Path | str,
    commit_sha: str,
    patch_text: str,
    timeout_seconds: float = 30.0,
) -> PatchApplyResult:
    """Validate and apply *patch_text* in a disposable detached ``git worktree`` with full cleanup."""
    ts = datetime.now(UTC).isoformat()
    root = Path(repo_root).resolve()
    validation = validate_unified_diff(patch_text)

    if not validation.valid:
        return PatchApplyResult(
            applied=False,
            validation=validation,
            command=(),
            exit_code=None,
            stdout="",
            stderr="; ".join(validation.errors),
            working_directory=str(root),
            repo_head=commit_sha,
            timestamp_utc=ts,
            timed_out=False,
            error_classification=f"validation_{validation.status.value}",
        )

    wt_parent = Path(tempfile.mkdtemp(prefix="graphlox_wt_"))
    wt_dir = wt_parent / "checkout"
    patch_file = wt_parent / "candidate.patch"
    patch_file.write_text(patch_text, encoding="utf-8")

    cmd = ("git", "-C", str(wt_dir), "apply", "--check", str(patch_file))
    try:
        add_proc = subprocess.run(
            ["git", "-C", str(root), "worktree", "add", "--detach", str(wt_dir), commit_sha],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        if add_proc.returncode != 0:
            return PatchApplyResult(
                applied=False,
                validation=validation,
                command=("git", "worktree", "add"),
                exit_code=add_proc.returncode,
                stdout=add_proc.stdout,
                stderr=add_proc.stderr,
                working_directory=str(wt_dir),
                repo_head=commit_sha,
                timestamp_utc=ts,
                timed_out=False,
                error_classification="worktree_setup_failed",
            )

        check_proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        if check_proc.returncode != 0:
            return PatchApplyResult(
                applied=False,
                validation=validation,
                command=cmd,
                exit_code=check_proc.returncode,
                stdout=check_proc.stdout,
                stderr=check_proc.stderr,
                working_directory=str(wt_dir),
                repo_head=commit_sha,
                timestamp_utc=ts,
                timed_out=False,
                error_classification="git_apply_failed",
            )

        apply_cmd = ("git", "-C", str(wt_dir), "apply", str(patch_file))
        ap_proc = subprocess.run(
            list(apply_cmd),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        return PatchApplyResult(
            applied=ap_proc.returncode == 0,
            validation=validation,
            command=apply_cmd,
            exit_code=ap_proc.returncode,
            stdout=ap_proc.stdout,
            stderr=ap_proc.stderr,
            working_directory=str(wt_dir),
            repo_head=commit_sha,
            timestamp_utc=ts,
            timed_out=False,
            error_classification=None if ap_proc.returncode == 0 else "git_apply_failed",
        )
    except subprocess.TimeoutExpired as exc:
        return PatchApplyResult(
            applied=False,
            validation=validation,
            command=cmd,
            exit_code=None,
            stdout=str(exc.stdout or ""),
            stderr=str(exc.stderr or f"Timed out after {timeout_seconds}s"),
            working_directory=str(wt_dir),
            repo_head=commit_sha,
            timestamp_utc=ts,
            timed_out=True,
            error_classification="patch_apply_timeout",
        )
    finally:
        subprocess.run(
            ["git", "-C", str(root), "worktree", "remove", "--force", str(wt_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        shutil.rmtree(wt_parent, ignore_errors=True)

