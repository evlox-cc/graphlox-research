"""Hardened Unified Diff Validation, Test-File Policy & Atomic Patch Pipeline (`patch_safety_v33.py`).

Implements every requirement of Section 6 without silent patch mutation:
  - Unified diff parsing, hunk boundary & arithmetic validation, duplicate file & overlapping-hunk
    detection, path confinement, verbatim disk context-line verification, partial/truncated patch
    detection, and repeated-output detection.
  - Explicit context-aware test-file write policy (`PatchTestWritePolicyV33`) distinguishing:
      * `NONE` (production-only patch)
      * `LEGITIMATE_TEST_CHANGE` (explicitly requested test task under `ALLOW_EXPLICIT_TEST_TASKS`)
      * `PROMPT_CONTEXT_TEST_COLLISION` (valid production fix + unrequested test edit)
      * `UNWANTED_TEST_ONLY_CHANGE` (test-only edit on a production bug-fix task)
      * `PATCH_GENERATION_ERROR` (malformed/truncated/overlapping diff)
  - Never silently modifies a patch: default `PRODUCTION_ONLY_REJECT` rejects unrequested test edits
    with an explicit reason; `LOGGED_VALIDATED_SEPARATION` logs every transformation and independently
    re-validates the separated production diff before allowing application.
  - Atomic patch application (`apply_patch_atomically_v33`) with verified rollback and full
    `PatchAuditRecord` preservation.
"""

from __future__ import annotations

import ast
import re
import subprocess
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from graphlox.product.v29_debug.patch_pipeline import (
    _check_path_safe,
    _clean_header_path,
    detect_repetition_or_truncation,
    extract_unified_diff_v29,
)
from graphlox.product.v32_bottleneck_corrections.patch_safety_policy import (
    _split_diff_by_file,
    is_test_file_path,
)

_HUNK_HDR_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchTestWriteModeV33(StrEnum):
    PRODUCTION_ONLY_REJECT = "production_only_reject"
    ALLOW_EXPLICIT_TEST_TASKS = "allow_explicit_test_tasks"
    LOGGED_VALIDATED_SEPARATION = "logged_validated_separation"


class PatchTestChangeClass(StrEnum):
    NONE = "none"
    LEGITIMATE_TEST_CHANGE = "legitimate_test_change"
    PROMPT_CONTEXT_TEST_COLLISION = "prompt_context_test_collision"
    UNWANTED_TEST_ONLY_CHANGE = "unwanted_test_only_change"
    PATCH_GENERATION_ERROR = "patch_generation_error"


@dataclass(frozen=True, slots=True)
class ParsedHunkV33:
    file_path: str
    hunk_index: int
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    old_lines: tuple[str, ...]
    new_lines: tuple[str, ...]
    raw_header: str


@dataclass(frozen=True, slots=True)
class DiffValidationReportV33:
    valid: bool
    target_files: tuple[str, ...]
    hunks: tuple[ParsedHunkV33, ...]
    errors: tuple[str, ...]
    duplicate_hunks_detected: bool
    overlapping_hunks_detected: bool
    context_mismatch_detected: bool
    suspected_truncation: bool
    repetition_detected: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "target_files": list(self.target_files),
            "hunk_count": len(self.hunks),
            "errors": list(self.errors),
            "duplicate_hunks_detected": self.duplicate_hunks_detected,
            "overlapping_hunks_detected": self.overlapping_hunks_detected,
            "context_mismatch_detected": self.context_mismatch_detected,
            "suspected_truncation": self.suspected_truncation,
            "repetition_detected": self.repetition_detected,
        }


@dataclass(frozen=True, slots=True)
class PatchAuditRecord:
    original_model_output: str
    parsed_diff: str | None
    test_change_classification: PatchTestChangeClass
    policy_mode: PatchTestWriteModeV33
    allowed_by_policy: bool
    rejection_reason: str | None
    transformations_logged: tuple[str, ...]
    independent_revalidation_ok: bool
    application_result: str  # "applied_clean" | "rejected_policy" | "rejected_validation" | "apply_failed" | "syntax_failed_rolled_back"
    changed_files: tuple[str, ...]
    blocked_test_files: tuple[str, ...]
    rollback_status: str  # "isolated_worktree_clean" | "not_needed" | "rolled_back_verified_clean" | "rollback_failed"
    git_diff_after_apply: str
    syntax_ok: bool
    validation_errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_model_output_len": len(self.original_model_output),
            "parsed_diff": self.parsed_diff,
            "test_change_classification": self.test_change_classification.value,
            "policy_mode": self.policy_mode.value,
            "allowed_by_policy": self.allowed_by_policy,
            "rejection_reason": self.rejection_reason,
            "transformations_logged": list(self.transformations_logged),
            "independent_revalidation_ok": self.independent_revalidation_ok,
            "application_result": self.application_result,
            "changed_files": list(self.changed_files),
            "blocked_test_files": list(self.blocked_test_files),
            "rollback_status": self.rollback_status,
            "git_diff_after_apply": self.git_diff_after_apply,
            "syntax_ok": self.syntax_ok,
            "validation_errors": list(self.validation_errors),
        }


def validate_unified_diff_v33(
    patch_text: str | None,
    *,
    snapshot_root: Path | str | None = None,
    raw_model_output: str | None = None,
) -> DiffValidationReportV33:
    """Strictly validate unified diff headers, paths, hunk counts, duplicate/overlapping hunks,
    truncation/repetition, and optional disk context lines."""
    errors: list[str] = []
    rep_flag = False
    suspected_trunc = False

    if raw_model_output:
        rep_flag, rep_msg = detect_repetition_or_truncation(raw_model_output)
        if rep_flag and rep_msg:
            if "Truncated" in rep_msg:
                suspected_trunc = True
            else:
                rep_flag = True
            errors.append(rep_msg)

    if not patch_text or not patch_text.strip():
        errors.append("Empty or missing unified diff")
        return DiffValidationReportV33(
            False, (), (), tuple(errors), False, False, False, suspected_trunc, rep_flag
        )

    root = Path(snapshot_root).resolve() if snapshot_root is not None else None
    lines = patch_text.replace("\r\n", "\n").splitlines()
    target_files: list[str] = []
    seen_files: set[str] = set()
    hunks: list[ParsedHunkV33] = []
    seen_hunk_sigs: set[tuple[str, int, int, tuple[str, ...], tuple[str, ...]]] = set()
    file_hunk_ranges: dict[str, list[tuple[int, int]]] = {}

    dup_hunk = False
    overlap_hunk = False
    ctx_mismatch = False
    cur_old_path: str | None = None
    cur_new_path: str | None = None
    has_old_hdr = False
    has_new_hdr = False

    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("diff --git "):
            if cur_old_path is not None and cur_new_path is not None:
                # Ensure previous file section actually had at least one hunk
                if not any(h.file_path == (cur_new_path if cur_new_path != "/dev/null" else cur_old_path) for h in hunks):
                    errors.append(f"Partial file diff without hunks for {cur_new_path or cur_old_path!r}")
            cur_old_path = None
            cur_new_path = None
            i += 1
            continue

        if ln.startswith("--- "):
            has_old_hdr = True
            cur_old_path = _clean_header_path(ln[4:])
            p_err = _check_path_safe(cur_old_path)
            if p_err:
                errors.append(p_err)
            i += 1
            continue

        if ln.startswith("+++ "):
            has_new_hdr = True
            cur_new_path = _clean_header_path(ln[4:])
            p_err = _check_path_safe(cur_new_path)
            if p_err:
                errors.append(p_err)
            eff_path = cur_new_path if (cur_new_path and cur_new_path != "/dev/null") else (cur_old_path or "")
            if eff_path:
                if eff_path in seen_files:
                    errors.append(f"Duplicate file section header for {eff_path!r}")
                seen_files.add(eff_path)
                target_files.append(eff_path)
                if root is not None and cur_old_path and cur_old_path != "/dev/null":
                    dp = (root / cur_old_path).resolve()
                    try:
                        dp.relative_to(root)
                        if not dp.is_file():
                            errors.append(f"Modified target file does not exist in snapshot: {cur_old_path!r}")
                    except ValueError:
                        errors.append(f"Path escapes snapshot root: {cur_old_path!r}")
            i += 1
            continue

        m = _HUNK_HDR_RE.match(ln)
        if not m:
            i += 1
            continue

        old_s = int(m.group(1))
        old_c = int(m.group(2)) if m.group(2) is not None else 1
        new_s = int(m.group(3))
        new_c = int(m.group(4)) if m.group(4) is not None else 1
        eff_file = (
            cur_new_path
            if (cur_new_path and cur_new_path != "/dev/null")
            else (cur_old_path or "<unknown>")
        )

        old_body: list[str] = []
        new_body: list[str] = []
        act_old = 0
        act_new = 0
        h_idx = len(hunks) + 1
        i += 1
        while i < len(lines):
            hl = lines[i]
            if hl.startswith(("diff --git ", "--- ", "+++ ", "@@ ")):
                break
            if hl.startswith("\\ No newline"):
                i += 1
                continue
            if hl.startswith("```"):
                errors.append(f"Unstripped markdown fence inside hunk #{h_idx} ({eff_file})")
                break
            if hl.startswith("-"):
                act_old += 1
                old_body.append(hl[1:])
            elif hl.startswith("+"):
                act_new += 1
                new_body.append(hl[1:])
            elif hl.startswith(" ") or hl == "":
                act_old += 1
                act_new += 1
                txt_l = hl[1:] if hl.startswith(" ") else ""
                old_body.append(txt_l)
                new_body.append(txt_l)
            else:
                errors.append(f"Invalid hunk prefix at line {i + 1} in {eff_file}: {hl[:40]!r}")
                break
            i += 1

        if act_old != old_c or act_new != new_c:
            if act_old < old_c and act_new <= new_c and i >= len(lines):
                suspected_trunc = True
            errors.append(
                f"Hunk #{h_idx} ({eff_file}) line count mismatch: header (-{old_c},+{new_c}) vs actual (-{act_old},+{act_new})"
            )

        sig = (eff_file, old_s, old_c, tuple(old_body), tuple(new_body))
        if sig in seen_hunk_sigs:
            dup_hunk = True
            errors.append(f"Duplicate hunk #{h_idx} detected in {eff_file} at L{old_s}")
        seen_hunk_sigs.add(sig)

        if old_c > 0:
            old_end = old_s + old_c - 1
            for prev_s, prev_e in file_hunk_ranges.get(eff_file, []):
                if not (old_end < prev_s or old_s > prev_e):
                    overlap_hunk = True
                    errors.append(
                        f"Overlapping hunk #{h_idx} in {eff_file}: L{old_s}-{old_end} overlaps prior L{prev_s}-{prev_e}"
                    )
                    break
            file_hunk_ranges.setdefault(eff_file, []).append((old_s, old_end))

        # Verify existing disk context lines when snapshot_root is supplied
        if root is not None and cur_old_path and cur_old_path != "/dev/null" and old_c > 0 and act_old == old_c:
            dp = (root / cur_old_path).resolve()
            if dp.is_file():
                disk_lines = dp.read_text(encoding="utf-8", errors="replace").splitlines()
                s_idx = old_s - 1
                e_idx = s_idx + old_c
                exact_at_pos = (
                    0 <= s_idx <= len(disk_lines)
                    and e_idx <= len(disk_lines)
                    and [x.rstrip() for x in disk_lines[s_idx:e_idx]] == [x.rstrip() for x in old_body]
                )
                if not exact_at_pos:
                    # Check if git-apply fuzz-0 relocated match exists nearby (+/- 50 lines)
                    norm_old = [x.rstrip() for x in old_body]
                    win_lo = max(0, s_idx - 50)
                    win_hi = min(len(disk_lines) - old_c, s_idx + 50)
                    relocated = any(
                        [x.rstrip() for x in disk_lines[k : k + old_c]] == norm_old
                        for k in range(win_lo, max(win_lo, win_hi + 1))
                    )
                    if not relocated:
                        ctx_mismatch = True
                        errors.append(
                            f"Hunk #{h_idx} ({eff_file} L{old_s}) context/removed lines do not match existing snapshot source"
                        )

        hunks.append(
            ParsedHunkV33(
                file_path=eff_file,
                hunk_index=h_idx,
                old_start=old_s,
                old_count=old_c,
                new_start=new_s,
                new_count=new_c,
                old_lines=tuple(old_body),
                new_lines=tuple(new_body),
                raw_header=ln,
            )
        )

    if not has_old_hdr or not has_new_hdr:
        errors.append("Missing '--- ' or '+++ ' unified diff headers")
    if not hunks:
        errors.append("No @@ hunk headers found in diff")
    elif cur_old_path is not None and cur_new_path is not None:
        eff_last = cur_new_path if cur_new_path != "/dev/null" else cur_old_path
        if eff_last and not any(h.file_path == eff_last for h in hunks):
            suspected_trunc = True
            errors.append(f"Trailing partial file header without hunks for {eff_last!r}")

    return DiffValidationReportV33(
        valid=(len(errors) == 0),
        target_files=tuple(target_files),
        hunks=tuple(hunks),
        errors=tuple(errors),
        duplicate_hunks_detected=dup_hunk,
        overlapping_hunks_detected=overlap_hunk,
        context_mismatch_detected=ctx_mismatch,
        suspected_truncation=suspected_trunc,
        repetition_detected=rep_flag,
    )


def is_explicit_test_modification_requested(issue_description: str) -> bool:
    """Detect whether the user issue explicitly asks to create or modify test files."""
    low = issue_description.lower()
    explicit_phrases = (
        "add a unit test",
        "add unit test",
        "add a regression test",
        "write a test",
        "update the test",
        "fix the failing test in tests/",
        "modify test_",
    )
    return any(p in low for p in explicit_phrases)


class AtomicPatchSafetyPipelineV33:
    """Context-aware test-file write policy + atomic worktree/in-place patch applicator with audit log."""

    def __init__(
        self,
        mode: PatchTestWriteModeV33 = PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT,
    ) -> None:
        self._mode = mode

    def evaluate_and_apply(
        self,
        *,
        snapshot_root: Path | str,
        raw_model_output: str,
        compiled_or_extracted_diff: str | None = None,
        issue_description: str = "",
        apply_in_place: bool = False,
    ) -> PatchAuditRecord:
        """Validate, classify test-file modifications, apply atomically, verify syntax, and record full audit trail."""
        root = Path(snapshot_root).resolve()
        parsed_diff = compiled_or_extracted_diff
        if parsed_diff is None:
            parsed_diff, _ = extract_unified_diff_v29(raw_model_output)

        val_rep = validate_unified_diff_v33(
            parsed_diff, snapshot_root=root, raw_model_output=raw_model_output
        )
        if not val_rep.valid or parsed_diff is None:
            return PatchAuditRecord(
                original_model_output=raw_model_output,
                parsed_diff=parsed_diff,
                test_change_classification=PatchTestChangeClass.PATCH_GENERATION_ERROR,
                policy_mode=self._mode,
                allowed_by_policy=False,
                rejection_reason="; ".join(val_rep.errors) or "Invalid unified diff",
                transformations_logged=(),
                independent_revalidation_ok=False,
                application_result="rejected_validation",
                changed_files=(),
                blocked_test_files=(),
                rollback_status="not_needed",
                git_diff_after_apply="",
                syntax_ok=False,
                validation_errors=val_rep.errors,
            )

        chunks = _split_diff_by_file(parsed_diff)
        prod_chunks = [(fp, body) for fp, body in chunks if not is_test_file_path(fp)]
        test_chunks = [(fp, body) for fp, body in chunks if is_test_file_path(fp)]
        prod_files = tuple(fp for fp, _ in prod_chunks)
        test_files = tuple(fp for fp, _ in test_chunks)
        explicit_test_req = is_explicit_test_modification_requested(issue_description)

        transformations: list[str] = []
        effective_diff = parsed_diff
        reval_ok = True

        # Classify test-file changes accurately (never blind!)
        if not test_files:
            t_class = PatchTestChangeClass.NONE
        elif explicit_test_req and self._mode == PatchTestWriteModeV33.ALLOW_EXPLICIT_TEST_TASKS:
            t_class = PatchTestChangeClass.LEGITIMATE_TEST_CHANGE
        elif prod_files and test_files:
            t_class = PatchTestChangeClass.PROMPT_CONTEXT_TEST_COLLISION
        else:
            t_class = PatchTestChangeClass.UNWANTED_TEST_ONLY_CHANGE

        # Enforce explicit policy decision
        if t_class in (PatchTestChangeClass.PROMPT_CONTEXT_TEST_COLLISION, PatchTestChangeClass.UNWANTED_TEST_ONLY_CHANGE):
            if self._mode in (PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT, PatchTestWriteModeV33.ALLOW_EXPLICIT_TEST_TASKS):
                reason = (
                    f"Rejected {t_class.value} under {self._mode.value}: unrequested test file modification "
                    f"{list(test_files)} would risk colliding with evaluation fixtures. Modify production files only."
                )
                return PatchAuditRecord(
                    original_model_output=raw_model_output,
                    parsed_diff=parsed_diff,
                    test_change_classification=t_class,
                    policy_mode=self._mode,
                    allowed_by_policy=False,
                    rejection_reason=reason,
                    transformations_logged=(),
                    independent_revalidation_ok=True,
                    application_result="rejected_policy",
                    changed_files=(),
                    blocked_test_files=test_files,
                    rollback_status="not_needed",
                    git_diff_after_apply="",
                    syntax_ok=False,
                    validation_errors=(reason,),
                )

            # `LOGGED_VALIDATED_SEPARATION`: reject if test-only; otherwise log separation & independently revalidate!
            if not prod_chunks:
                reason = f"Rejected {t_class.value}: patch modified ONLY test files {list(test_files)} with zero production edits."
                return PatchAuditRecord(
                    original_model_output=raw_model_output,
                    parsed_diff=parsed_diff,
                    test_change_classification=t_class,
                    policy_mode=self._mode,
                    allowed_by_policy=False,
                    rejection_reason=reason,
                    transformations_logged=(),
                    independent_revalidation_ok=False,
                    application_result="rejected_policy",
                    changed_files=(),
                    blocked_test_files=test_files,
                    rollback_status="not_needed",
                    git_diff_after_apply="",
                    syntax_ok=False,
                    validation_errors=(reason,),
                )

            effective_diff = "".join(body for _, body in prod_chunks)
            transformations.append(
                f"separated_unrequested_test_files:{','.join(test_files)};retained_production_files:{','.join(prod_files)}"
            )
            reval = validate_unified_diff_v33(effective_diff, snapshot_root=root)
            reval_ok = reval.valid
            if not reval_ok:
                reason = f"Separated production diff failed independent re-validation: {'; '.join(reval.errors)}"
                return PatchAuditRecord(
                    original_model_output=raw_model_output,
                    parsed_diff=effective_diff,
                    test_change_classification=t_class,
                    policy_mode=self._mode,
                    allowed_by_policy=False,
                    rejection_reason=reason,
                    transformations_logged=tuple(transformations),
                    independent_revalidation_ok=False,
                    application_result="rejected_validation",
                    changed_files=(),
                    blocked_test_files=test_files,
                    rollback_status="not_needed",
                    git_diff_after_apply="",
                    syntax_ok=False,
                    validation_errors=reval.errors,
                )

        # Atomic application + Python AST syntax check + rollback verification
        if not apply_in_place:
            return self._apply_in_isolated_worktree(
                root=root,
                raw_model_output=raw_model_output,
                effective_diff=effective_diff,
                t_class=t_class,
                blocked_tests=(test_files if transformations else ()),
                transformations=tuple(transformations),
                reval_ok=reval_ok,
            )
        return self._apply_in_place_with_rollback(
            root=root,
            raw_model_output=raw_model_output,
            effective_diff=effective_diff,
            t_class=t_class,
            blocked_tests=(test_files if transformations else ()),
            transformations=tuple(transformations),
            reval_ok=reval_ok,
        )

    def _apply_in_isolated_worktree(
        self,
        *,
        root: Path,
        raw_model_output: str,
        effective_diff: str,
        t_class: PatchTestChangeClass,
        blocked_tests: tuple[str, ...],
        transformations: tuple[str, ...],
        reval_ok: bool,
    ) -> PatchAuditRecord:
        with tempfile.TemporaryDirectory(prefix="glox_v33_wt_") as td:
            wt = Path(td) / "wt"
            try:
                subprocess.run(
                    ["git", "-C", str(root), "worktree", "add", "--detach", str(wt), "HEAD"],
                    check=True, capture_output=True, text=True, timeout=30,
                )
                chk = subprocess.run(
                    ["git", "-C", str(wt), "apply", "--check", "-"],
                    input=effective_diff, capture_output=True, text=True, timeout=30,
                )
                if chk.returncode != 0:
                    err = f"git apply --check failed: {(chk.stderr or chk.stdout).strip()[:260]}"
                    return PatchAuditRecord(
                        original_model_output=raw_model_output,
                        parsed_diff=effective_diff,
                        test_change_classification=t_class,
                        policy_mode=self._mode,
                        allowed_by_policy=True,
                        rejection_reason=err,
                        transformations_logged=transformations,
                        independent_revalidation_ok=reval_ok,
                        application_result="apply_failed",
                        changed_files=(),
                        blocked_test_files=blocked_tests,
                        rollback_status="isolated_worktree_clean",
                        git_diff_after_apply="",
                        syntax_ok=False,
                        validation_errors=(err,),
                    )

                subprocess.run(
                    ["git", "-C", str(wt), "apply", "-"],
                    input=effective_diff, check=True, capture_output=True, text=True, timeout=30,
                )
                st = subprocess.run(
                    ["git", "-C", str(wt), "status", "--porcelain"],
                    check=True, capture_output=True, text=True, timeout=30,
                )
                changed = tuple(ln[3:].strip() for ln in st.stdout.splitlines() if ln.strip())
                gd = subprocess.run(
                    ["git", "-C", str(wt), "diff"],
                    check=True, capture_output=True, text=True, timeout=30,
                ).stdout

                syn_errs: list[str] = []
                for mf in changed:
                    fp = wt / mf
                    if fp.suffix == ".py" and fp.is_file():
                        try:
                            ast.parse(fp.read_text(encoding="utf-8", errors="replace"), filename=mf)
                        except SyntaxError as exc:
                            syn_errs.append(f"SyntaxError in {mf} line {exc.lineno}: {exc.msg}")

                if syn_errs:
                    return PatchAuditRecord(
                        original_model_output=raw_model_output,
                        parsed_diff=effective_diff,
                        test_change_classification=t_class,
                        policy_mode=self._mode,
                        allowed_by_policy=True,
                        rejection_reason="; ".join(syn_errs),
                        transformations_logged=transformations,
                        independent_revalidation_ok=reval_ok,
                        application_result="syntax_failed_rolled_back",
                        changed_files=changed,
                        blocked_test_files=blocked_tests,
                        rollback_status="isolated_worktree_clean",
                        git_diff_after_apply="",
                        syntax_ok=False,
                        validation_errors=tuple(syn_errs),
                    )

                return PatchAuditRecord(
                    original_model_output=raw_model_output,
                    parsed_diff=effective_diff,
                    test_change_classification=t_class,
                    policy_mode=self._mode,
                    allowed_by_policy=True,
                    rejection_reason=None,
                    transformations_logged=transformations,
                    independent_revalidation_ok=reval_ok,
                    application_result="applied_clean",
                    changed_files=changed,
                    blocked_test_files=blocked_tests,
                    rollback_status="isolated_worktree_clean",
                    git_diff_after_apply=gd,
                    syntax_ok=True,
                    validation_errors=(),
                )
            finally:
                subprocess.run(
                    ["git", "-C", str(root), "worktree", "remove", "--force", str(wt)],
                    check=False, capture_output=True, text=True, timeout=30,
                )

    def _apply_in_place_with_rollback(
        self,
        *,
        root: Path,
        raw_model_output: str,
        effective_diff: str,
        t_class: PatchTestChangeClass,
        blocked_tests: tuple[str, ...],
        transformations: tuple[str, ...],
        reval_ok: bool,
    ) -> PatchAuditRecord:
        def _rollback() -> str:
            subprocess.run(["git", "-C", str(root), "reset", "--hard", "HEAD"], check=False, capture_output=True, timeout=30)
            subprocess.run(["git", "-C", str(root), "clean", "-fd"], check=False, capture_output=True, timeout=30)
            st_rb = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True, timeout=30)
            return "rolled_back_verified_clean" if not st_rb.stdout.strip() else "rollback_failed"

        chk = subprocess.run(
            ["git", "-C", str(root), "apply", "--check", "-"],
            input=effective_diff, capture_output=True, text=True, timeout=30,
        )
        if chk.returncode != 0:
            err = f"git apply --check failed: {(chk.stderr or chk.stdout).strip()[:260]}"
            return PatchAuditRecord(
                original_model_output=raw_model_output,
                parsed_diff=effective_diff,
                test_change_classification=t_class,
                policy_mode=self._mode,
                allowed_by_policy=True,
                rejection_reason=err,
                transformations_logged=transformations,
                independent_revalidation_ok=reval_ok,
                application_result="apply_failed",
                changed_files=(),
                blocked_test_files=blocked_tests,
                rollback_status="not_needed",
                git_diff_after_apply="",
                syntax_ok=False,
                validation_errors=(err,),
            )

        app = subprocess.run(
            ["git", "-C", str(root), "apply", "-"],
            input=effective_diff, capture_output=True, text=True, timeout=30,
        )
        if app.returncode != 0:
            rb_st = _rollback()
            err = f"git apply failed mid-transaction: {(app.stderr or app.stdout).strip()[:260]}"
            return PatchAuditRecord(
                original_model_output=raw_model_output,
                parsed_diff=effective_diff,
                test_change_classification=t_class,
                policy_mode=self._mode,
                allowed_by_policy=True,
                rejection_reason=err,
                transformations_logged=transformations,
                independent_revalidation_ok=reval_ok,
                application_result="apply_failed",
                changed_files=(),
                blocked_test_files=blocked_tests,
                rollback_status=rb_st,
                git_diff_after_apply="",
                syntax_ok=False,
                validation_errors=(err,),
            )

        st = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True, timeout=30)
        changed = tuple(ln[3:].strip() for ln in st.stdout.splitlines() if ln.strip())
        syn_errs: list[str] = []
        for mf in changed:
            fp = root / mf
            if fp.suffix == ".py" and fp.is_file():
                try:
                    ast.parse(fp.read_text(encoding="utf-8", errors="replace"), filename=mf)
                except SyntaxError as exc:
                    syn_errs.append(f"SyntaxError in {mf} line {exc.lineno}: {exc.msg}")

        if syn_errs:
            rb_st = _rollback()
            return PatchAuditRecord(
                original_model_output=raw_model_output,
                parsed_diff=effective_diff,
                test_change_classification=t_class,
                policy_mode=self._mode,
                allowed_by_policy=True,
                rejection_reason="; ".join(syn_errs),
                transformations_logged=transformations,
                independent_revalidation_ok=reval_ok,
                application_result="syntax_failed_rolled_back",
                changed_files=(),
                blocked_test_files=blocked_tests,
                rollback_status=rb_st,
                git_diff_after_apply="",
                syntax_ok=False,
                validation_errors=tuple(syn_errs),
            )

        gd = subprocess.run(["git", "-C", str(root), "diff"], capture_output=True, text=True, timeout=30).stdout
        return PatchAuditRecord(
            original_model_output=raw_model_output,
            parsed_diff=effective_diff,
            test_change_classification=t_class,
            policy_mode=self._mode,
            allowed_by_policy=True,
            rejection_reason=None,
            transformations_logged=transformations,
            independent_revalidation_ok=reval_ok,
            application_result="applied_clean",
            changed_files=changed,
            blocked_test_files=blocked_tests,
            rollback_status="not_needed",
            git_diff_after_apply=gd,
            syntax_ok=True,
            validation_errors=(),
        )
