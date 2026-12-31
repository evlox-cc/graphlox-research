"""Hardened Deterministic Patch Extraction, Validation & Compilation Pipeline (`SD-02` Fix).

Fixes confirmed forensic defects in `v28-coding-reliability-candidate-01`:
1. Delimiter-resilient SEARCH/REPLACE extraction (`matplotlib-14623` emitted `<<<END` instead
   of `>>>END` and an extra `<<<END` before `===`; also handles `=======` and optional `<<<REPLACE`).
2. Degenerate repetition-loop & truncation detection (`matplotlib-25479` repeated `_cmap_name_to_visible`
   100+ times until token cutoff).
3. Atomic all-or-nothing multi-edit compilation with per-edit `EditDiagnostic`: NEVER silently applies
   partial edits or ambiguous matches; strictly rejects path traversal, duplicate anchors, missing anchors,
   and no-op edits.
4. Strict unified-diff extraction & validation (`validate_unified_diff_v29`) with truncation detection.
"""

from __future__ import annotations

import difflib
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.product.v28_coding_reliability.patch_pipeline import SearchReplaceEdit

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

# SD-02: Resilient, unambiguous SEARCH/REPLACE grammar accepting exact observed model delimiter variants:
# - `FILE: path` (optionally wrapped in backticks/quotes)
# - `<<<SEARCH` or `<<<<<<< SEARCH`
# - optional `<<<END` immediately before `===` / `=======`
# - optional `<<<REPLACE` / `>>>REPLACE` immediately after `===` / `=======`
# - closing `>>>END`, `<<<END`, `>>>>>>> END`, `>>>>>>> REPLACE`
_SR_V29_RE = re.compile(
    r"FILE:\s*([^\n]+?)\s*\n"
    r"(?:```[a-zA-Z0-9_-]*\s*\n)?"
    r"<{3,7}\s*SEARCH\s*\n"
    r"(.*?)\n"
    r"(?:(?:<{3,7}|>{3,7})\s*END\s*\n)?"
    r"={3,7}\s*\n"
    r"(?:(?:<{3,7}|>{3,7})\s*REPLACE\s*\n)?"
    r"(.*?)\n"
    r"(?:>{3,7}|<{3,7})\s*(?:END|REPLACE)",
    re.DOTALL,
)


@dataclass(frozen=True, slots=True)
class PatchValidationResultV29:
    valid: bool
    errors: tuple[str, ...]
    target_files: tuple[str, ...]
    hunk_count: int
    suspected_truncation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": list(self.errors),
            "target_files": list(self.target_files),
            "hunk_count": self.hunk_count,
            "suspected_truncation": self.suspected_truncation,
        }


@dataclass(frozen=True, slots=True)
class EditDiagnostic:
    edit_index: int
    file_path: str
    status: str  # "matched_exact" | "matched_ws_norm" | "matched_uniform_indent" | "failed"
    match_line: int | None
    indent_shift: int
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "edit_index": self.edit_index,
            "file_path": self.file_path,
            "status": self.status,
            "match_line": self.match_line,
            "indent_shift": self.indent_shift,
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class SearchReplaceCompileResultV29:
    ok: bool
    unified_diff: str | None
    errors: tuple[str, ...]
    edits_extracted: int
    files_modified: tuple[str, ...]
    diagnostics: tuple[EditDiagnostic, ...]
    partial_failure_rolled_back: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "edits_extracted": self.edits_extracted,
            "files_modified": list(self.files_modified),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "partial_failure_rolled_back": self.partial_failure_rolled_back,
        }


def detect_repetition_or_truncation(response_text: str) -> tuple[bool, str | None]:
    """Detect degenerate repetition loops (e.g., `matplotlib-25479`) or unclosed code blocks."""
    lines = [ln.strip() for ln in response_text.splitlines() if ln.strip()]
    if len(lines) >= 8:
        run_len = 1
        for i in range(1, len(lines)):
            if lines[i] == lines[i - 1] and len(lines[i]) >= 8:
                run_len += 1
                if run_len >= 6:
                    return True, f"Degenerate repetition loop detected ({run_len}+ identical lines: {lines[i][:60]!r})"
            else:
                run_len = 1
    # Check unclosed SEARCH block
    if "<<<SEARCH" in response_text or "<<<<<<< SEARCH" in response_text:
        has_close = bool(re.search(r"(?:>{3,7}|<{3,7})\s*(?:END|REPLACE)", response_text))
        if not has_close:
            return True, "Truncated SEARCH/REPLACE response (missing closing >>>END marker)"
    # Check unclosed diff fence
    if response_text.count("```") % 2 == 1:
        return True, "Truncated response (unclosed markdown code fence)"
    return False, None


def _clean_header_path(raw: str) -> str:
    p = raw.strip().split("\t")[0].strip().strip("`\"'")
    if p.startswith(("a/", "b/")):
        p = p[2:]
    return p


def _check_path_safe(rel_path: str) -> str | None:
    if not rel_path or rel_path == "/dev/null":
        return None
    if rel_path.startswith(("/", "\\")) or ":" in rel_path.split("/")[0]:
        return f"Absolute or drive-prefixed path rejected: {rel_path!r}"
    if ".." in Path(rel_path).parts:
        return f"Path traversal rejected: {rel_path!r}"
    return None


def extract_unified_diff_v29(response_text: str) -> tuple[str | None, str]:
    """Extract unified diff cleanly across multiple fenced blocks or unfenced diffs."""
    clean = response_text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.findall(r"```(?:diff|patch)?\s*\n(.*?)```", clean, re.DOTALL)
    valid_blocks = [b.strip() for b in blocks if ("--- " in b and "+++ " in b)]
    if valid_blocks:
        return "\n".join(valid_blocks) + "\n", f"extracted_{len(valid_blocks)}_fenced_block(s)"
    if "--- " in clean and "+++ " in clean:
        idx = clean.find("diff --git")
        if idx == -1:
            idx = clean.find("--- ")
        cand = clean[idx:].strip()
        if cand:
            return cand + "\n", "extracted_unfenced_diff"
    return None, "No unified diff found in model response"


def validate_unified_diff_v29(patch_text: str | None) -> PatchValidationResultV29:
    """Strictly validate unified-diff syntax, hunk arithmetic, path confinement, and truncation."""
    if not patch_text or not patch_text.strip():
        return PatchValidationResultV29(False, ("Empty patch",), (), 0, False)

    lines = patch_text.replace("\r\n", "\n").splitlines()
    errors: list[str] = []
    target_files: list[str] = []
    seen_files: set[str] = set()
    hunks_found = 0
    has_old_hdr = False
    has_new_hdr = False
    suspected_trunc = False

    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("--- "):
            has_old_hdr = True
            err = _check_path_safe(_clean_header_path(ln[4:]))
            if err:
                errors.append(err)
            i += 1
            continue
        if ln.startswith("+++ "):
            has_new_hdr = True
            p = _clean_header_path(ln[4:])
            err = _check_path_safe(p)
            if err:
                errors.append(err)
            if p and p != "/dev/null":
                if p in seen_files:
                    errors.append(f"Duplicate file header for {p!r}")
                seen_files.add(p)
                target_files.append(p)
            i += 1
            continue
        m = _HUNK_RE.match(ln)
        if not m:
            i += 1
            continue

        hunks_found += 1
        exp_old = int(m.group(2)) if m.group(2) is not None else 1
        exp_new = int(m.group(4)) if m.group(4) is not None else 1
        act_old = 0
        act_new = 0
        i += 1
        while i < len(lines):
            hl = lines[i]
            if hl.startswith(("diff --git ", "--- ", "+++ ", "@@ ")):
                break
            if hl.startswith("\\ No newline"):
                i += 1
                continue
            if hl.startswith("```"):
                errors.append(f"Unstripped markdown fence inside hunk #{hunks_found}")
                break
            if hl.startswith("-"):
                act_old += 1
            elif hl.startswith("+"):
                act_new += 1
            elif hl.startswith(" ") or hl == "":
                act_old += 1
                act_new += 1
            else:
                errors.append(f"Unexpected hunk line prefix at line {i + 1}: {hl[:40]!r}")
                break
            i += 1

        if act_old != exp_old or act_new != exp_new:
            if act_old < exp_old and act_new < exp_new and i >= len(lines):
                suspected_trunc = True
            errors.append(
                f"Hunk #{hunks_found} count mismatch: header (-{exp_old},+{exp_new}) vs body (-{act_old},+{act_new})"
            )

    if not has_old_hdr or not has_new_hdr:
        errors.append("Missing '--- ' or '+++ ' file headers")
    if hunks_found == 0:
        errors.append("No @@ hunk headers found")

    return PatchValidationResultV29(
        valid=(len(errors) == 0),
        errors=tuple(errors),
        target_files=tuple(target_files),
        hunk_count=hunks_found,
        suspected_truncation=suspected_trunc,
    )


def _strip_accidental_line_prefixes(block: str) -> str:
    lines = block.splitlines()
    non_empty = [ln for ln in lines if ln.strip()]
    if non_empty and all(re.match(r"^\s*\d+\s*\|\s?", ln) for ln in non_empty):
        return "\n".join(re.sub(r"^\s*\d+\s*\|\s?", "", ln) if ln.strip() else "" for ln in lines)
    return block


def extract_search_replace_blocks_v29(response_text: str) -> list[SearchReplaceEdit]:
    """Extract resilient, unambiguous SEARCH/REPLACE blocks (`SD-02` fix)."""
    clean = response_text.replace("\r\n", "\n").replace("\r", "\n")
    edits: list[SearchReplaceEdit] = []
    for m in _SR_V29_RE.finditer(clean):
        fp = _clean_header_path(m.group(1))
        search_raw = _strip_accidental_line_prefixes(m.group(2))
        replace_raw = _strip_accidental_line_prefixes(m.group(3))
        if fp and search_raw.strip():
            edits.append(SearchReplaceEdit(file_path=fp, search_block=search_raw, replace_block=replace_raw))
    return edits


def compile_search_replace_to_diff_v29(
    snapshot_root: Path | str,
    edits: list[SearchReplaceEdit],
) -> SearchReplaceCompileResultV29:
    """Compile verbatim SEARCH/REPLACE edits atomically with full per-edit diagnostics.

    Strict safety guarantees:
    - All-or-nothing atomicity: if Edit #3 of 5 fails, NOTHING is emitted (`partial_failure_rolled_back=True`).
    - Zero silent ambiguity: duplicate anchors are rejected cleanly.
    - Deterministic matching cascade ONLY:
      1. Exact unique verbatim substring match;
      2. Unique trailing-whitespace-normalized line match;
      3. Unique uniform-indentation-shift match (exact dedented line equality + single constant indent shift).
    """
    if not edits:
        return SearchReplaceCompileResultV29(
            False, None, ("No SEARCH/REPLACE edit blocks extracted",), 0, (), (), False
        )

    root = Path(snapshot_root).resolve()
    file_contents: dict[str, str] = {}
    orig_contents: dict[str, str] = {}
    errors: list[str] = []
    diags: list[EditDiagnostic] = []
    succeeded_count = 0

    for idx, edit in enumerate(edits, start=1):
        p_err = _check_path_safe(edit.file_path)
        if p_err:
            msg = f"Edit #{idx}: {p_err}"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        disk_path = (root / edit.file_path).resolve()
        try:
            disk_path.relative_to(root)
        except ValueError:
            msg = f"Edit #{idx}: Path escape rejected: {edit.file_path!r}"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        if not disk_path.is_file():
            msg = f"Edit #{idx}: Target file does not exist: {edit.file_path!r}"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        if edit.file_path not in file_contents:
            txt = disk_path.read_text(encoding="utf-8", errors="replace")
            orig_contents[edit.file_path] = txt
            file_contents[edit.file_path] = txt

        cur = file_contents[edit.file_path]
        if edit.search_block == edit.replace_block:
            msg = f"Edit #{idx} ({edit.file_path}): No-op edit (SEARCH == REPLACE)"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        exact_count = cur.count(edit.search_block)
        if exact_count == 1:
            pos = cur.index(edit.search_block)
            line_no = cur[:pos].count("\n") + 1
            file_contents[edit.file_path] = cur.replace(edit.search_block, edit.replace_block, 1)
            succeeded_count += 1
            diags.append(EditDiagnostic(idx, edit.file_path, "matched_exact", line_no, 0))
            continue
        if exact_count > 1:
            msg = f"Edit #{idx} ({edit.file_path}): Ambiguous SEARCH block matched {exact_count} times"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        # Tier 2: trailing-whitespace-normalized unique line match
        src_lines = cur.splitlines(keepends=True)
        n_lines = [l.rstrip() for l in cur.splitlines()]
        s_lines = [l.rstrip() for l in edit.search_block.splitlines()]
        ws_matches = [
            k for k in range(len(n_lines) - len(s_lines) + 1)
            if s_lines and n_lines[k : k + len(s_lines)] == s_lines
        ]
        if len(ws_matches) == 1:
            k = ws_matches[0]
            rep_lines = [l + "\n" for l in edit.replace_block.splitlines()]
            file_contents[edit.file_path] = "".join(src_lines[:k] + rep_lines + src_lines[k + len(s_lines) :])
            succeeded_count += 1
            diags.append(EditDiagnostic(idx, edit.file_path, "matched_ws_norm", k + 1, 0))
            continue
        if len(ws_matches) > 1:
            msg = f"Edit #{idx} ({edit.file_path}): Ambiguous whitespace-normalized SEARCH matched {len(ws_matches)} times"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        # Tier 3: deterministic unique uniform-indentation-shift match
        s_dedent = textwrap.dedent(edit.search_block).splitlines()
        s_dedent_r = [l.rstrip() for l in s_dedent]
        u_matches: list[tuple[int, int]] = []
        if s_dedent_r:
            for k in range(len(src_lines) - len(s_dedent_r) + 1):
                win_raw = [l.rstrip("\r\n") for l in src_lines[k : k + len(s_dedent_r)]]
                win_ded = [l.rstrip() for l in textwrap.dedent("\n".join(win_raw)).splitlines()]
                if win_ded == s_dedent_r:
                    shifts = {
                        (len(w) - len(w.lstrip(" "))) - (len(sd) - len(sd.lstrip(" ")))
                        for w, sd in zip(win_raw, s_dedent)
                        if w.strip() and sd.strip()
                    }
                    if len(shifts) == 1:
                        u_matches.append((k, next(iter(shifts))))

        if len(u_matches) == 1:
            k, shift = u_matches[0]
            r_dedent = textwrap.dedent(edit.replace_block).splitlines()
            pad = " " * max(0, shift)
            rep_lines = [(pad + l if l.strip() else "") + "\n" for l in r_dedent]
            file_contents[edit.file_path] = "".join(src_lines[:k] + rep_lines + src_lines[k + len(s_dedent_r) :])
            succeeded_count += 1
            diags.append(EditDiagnostic(idx, edit.file_path, "matched_uniform_indent", k + 1, shift))
            continue
        if len(u_matches) > 1:
            msg = f"Edit #{idx} ({edit.file_path}): Ambiguous uniform-indent SEARCH matched {len(u_matches)} times"
            errors.append(msg)
            diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))
            continue

        first_ln = edit.search_block.splitlines()[0][:70] if edit.search_block.splitlines() else ""
        msg = f"Edit #{idx} ({edit.file_path}): SEARCH block not found verbatim in file (first line: {first_ln!r})"
        errors.append(msg)
        diags.append(EditDiagnostic(idx, edit.file_path, "failed", None, 0, msg))

    if errors:
        return SearchReplaceCompileResultV29(
            ok=False,
            unified_diff=None,
            errors=tuple(errors),
            edits_extracted=len(edits),
            files_modified=(),
            diagnostics=tuple(diags),
            partial_failure_rolled_back=(succeeded_count > 0),
        )

    diff_chunks: list[str] = []
    mod_files: list[str] = []
    for fp in orig_contents:
        if orig_contents[fp] == file_contents[fp]:
            continue
        mod_files.append(fp)
        ud = list(
            difflib.unified_diff(
                orig_contents[fp].splitlines(keepends=True),
                file_contents[fp].splitlines(keepends=True),
                fromfile=f"a/{fp}",
                tofile=f"b/{fp}",
                n=3,
            )
        )
        if ud:
            diff_chunks.append(f"diff --git a/{fp} b/{fp}\n" + "".join(ud))

    if not diff_chunks:
        return SearchReplaceCompileResultV29(
            False, None, ("Compiled diff was empty",), len(edits), (), tuple(diags), False
        )

    full_diff = "".join(diff_chunks)
    if not full_diff.endswith("\n"):
        full_diff += "\n"
    return SearchReplaceCompileResultV29(
        ok=True,
        unified_diff=full_diff,
        errors=(),
        edits_extracted=len(edits),
        files_modified=tuple(mod_files),
        diagnostics=tuple(diags),
        partial_failure_rolled_back=False,
    )
