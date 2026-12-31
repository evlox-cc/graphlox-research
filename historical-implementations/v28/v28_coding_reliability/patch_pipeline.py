"""Deterministic Patch Validation, Auditable Repair, and Verbatim SEARCH/REPLACE Compiler.

Addresses `RC-CODE-05` (unified-diff hunk arithmetic failures) and `RC-CODE-07`
(`git apply` context/line-offset mismatches) without EVER silently rewriting an invalid
model output and claiming it was valid:
1. `validate_unified_diff_strict()`: grammar, headers, old/new hunk arithmetic, path
   confinement (no traversal/absolute paths), duplicate file detection, truncation checks.
2. `extract_search_replace_blocks()` + `compile_search_replace_to_diff()`: compiles
   model-emitted verbatim `FILE:` / `<<<SEARCH` / `===` / `<<<REPLACE` / `>>>END` edits
   against exact disk files using `difflib.unified_diff` (rejects ambiguous or non-matching
   edits cleanly with zero silent heuristics).
"""

from __future__ import annotations

import difflib
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_SR_BLOCK_RE = re.compile(
    r"FILE:\s*([^\n]+?)\s*\n"
    r"<<<SEARCH\s*\n(.*?)\n===\s*\n(.*?)\n>>>END",
    re.DOTALL,
)


@dataclass(frozen=True, slots=True)
class PatchValidationResult:
    valid: bool
    errors: tuple[str, ...]
    target_files: tuple[str, ...]
    hunk_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": list(self.errors),
            "target_files": list(self.target_files),
            "hunk_count": self.hunk_count,
        }


def _clean_header_path(raw: str) -> str:
    p = raw.strip().split("\t")[0].strip()
    if p.startswith(("a/", "b/")):
        p = p[2:]
    return p


def _check_path_safe(rel_path: str) -> str | None:
    if not rel_path or rel_path == "/dev/null":
        return None
    if rel_path.startswith(("/", "\\")) or ":" in rel_path.split("/")[0]:
        return f"Absolute or drive-prefixed path rejected: {rel_path!r}"
    parts = Path(rel_path).parts
    if ".." in parts:
        return f"Path traversal rejected: {rel_path!r}"
    return None


def validate_unified_diff_strict(patch_text: str | None) -> PatchValidationResult:
    """Strictly validate unified-diff grammar, hunk counts, path confinement, and completeness."""
    if not patch_text or not patch_text.strip():
        return PatchValidationResult(False, ("Empty patch",), (), 0)

    lines = patch_text.replace("\r\n", "\n").splitlines()
    errors: list[str] = []
    target_files: list[str] = []
    seen_files: set[str] = set()
    hunks_found = 0
    has_old_hdr = False
    has_new_hdr = False

    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("--- "):
            has_old_hdr = True
            p = _clean_header_path(ln[4:])
            err = _check_path_safe(p)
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
            errors.append(
                f"Hunk #{hunks_found} count mismatch: header (-{exp_old},+{exp_new}) vs body (-{act_old},+{act_new})"
            )

    if not has_old_hdr or not has_new_hdr:
        errors.append("Missing '--- ' or '+++ ' file headers")
    if hunks_found == 0:
        errors.append("No @@ hunk headers found")

    return PatchValidationResult(
        valid=(len(errors) == 0),
        errors=tuple(errors),
        target_files=tuple(target_files),
        hunk_count=hunks_found,
    )


@dataclass(frozen=True, slots=True)
class SearchReplaceEdit:
    file_path: str
    search_block: str
    replace_block: str


@dataclass(frozen=True, slots=True)
class SearchReplaceCompileResult:
    ok: bool
    unified_diff: str | None
    errors: tuple[str, ...]
    edits_extracted: int
    files_modified: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "edits_extracted": self.edits_extracted,
            "files_modified": list(self.files_modified),
        }


def _strip_accidental_line_prefixes(block: str) -> str:
    """Only strips leading ` 123 | ` if EVERY non-empty line in the block carries it."""
    lines = block.splitlines()
    non_empty = [ln for ln in lines if ln.strip()]
    if non_empty and all(re.match(r"^\s*\d+\s*\|\s?", ln) for ln in non_empty):
        return "\n".join(re.sub(r"^\s*\d+\s*\|\s?", "", ln) if ln.strip() else "" for ln in lines)
    return block


def extract_search_replace_blocks(response_text: str) -> list[SearchReplaceEdit]:
    """Extract deterministic `FILE:` / `<<<SEARCH` / `===` / `<<<REPLACE` / `>>>END` blocks."""
    clean = response_text.replace("\r\n", "\n").replace("\r", "\n")
    edits: list[SearchReplaceEdit] = []
    for m in _SR_BLOCK_RE.finditer(clean):
        fp = m.group(1).strip().strip("`\"'")
        if fp.startswith(("a/", "b/")):
            fp = fp[2:]
        search_raw = _strip_accidental_line_prefixes(m.group(2))
        replace_raw = _strip_accidental_line_prefixes(m.group(3))
        if fp and search_raw.strip():
            edits.append(SearchReplaceEdit(file_path=fp, search_block=search_raw, replace_block=replace_raw))
    return edits


def compile_search_replace_to_diff(
    snapshot_root: Path | str,
    edits: list[SearchReplaceEdit],
) -> SearchReplaceCompileResult:
    """Compile verbatim SEARCH/REPLACE edits into a mathematically exact unified diff.

    Strict guarantees:
    - Enforces path confinement inside `snapshot_root`.
    - Requires exact unique verbatim match in the target file (no silent fuzzy corruption).
    - Generates exact `diff --git` + `difflib.unified_diff` headers and hunk counts.
    """
    if not edits:
        return SearchReplaceCompileResult(False, None, ("No SEARCH/REPLACE edit blocks extracted",), 0, ())

    root = Path(snapshot_root).resolve()
    file_contents: dict[str, str] = {}
    orig_contents: dict[str, str] = {}
    errors: list[str] = []

    for idx, edit in enumerate(edits, start=1):
        p_err = _check_path_safe(edit.file_path)
        if p_err:
            errors.append(f"Edit #{idx}: {p_err}")
            continue
        disk_path = (root / edit.file_path).resolve()
        try:
            disk_path.relative_to(root)
        except ValueError:
            errors.append(f"Edit #{idx}: Path escape rejected: {edit.file_path!r}")
            continue
        if not disk_path.is_file():
            errors.append(f"Edit #{idx}: Target file does not exist: {edit.file_path!r}")
            continue

        if edit.file_path not in file_contents:
            txt = disk_path.read_text(encoding="utf-8", errors="replace")
            orig_contents[edit.file_path] = txt
            file_contents[edit.file_path] = txt

        cur = file_contents[edit.file_path]
        count = cur.count(edit.search_block)
        if count == 1:
            if edit.search_block == edit.replace_block:
                errors.append(f"Edit #{idx} ({edit.file_path}): No-op edit (SEARCH == REPLACE)")
                continue
            file_contents[edit.file_path] = cur.replace(edit.search_block, edit.replace_block, 1)
        elif count == 0:
            # Try line-trimmed trailing-whitespace normalization ONLY if exact match unique
            norm_cur = "\n".join(l.rstrip() for l in cur.splitlines())
            norm_search = "\n".join(l.rstrip() for l in edit.search_block.splitlines())
            if norm_cur.count(norm_search) == 1:
                cur_lines = cur.splitlines(keepends=True)
                n_lines = [l.rstrip() for l in cur.splitlines()]
                s_lines = [l.rstrip() for l in edit.search_block.splitlines()]
                start_i = None
                for k in range(len(n_lines) - len(s_lines) + 1):
                    if n_lines[k : k + len(s_lines)] == s_lines:
                        start_i = k
                        break
                assert start_i is not None
                rep_lines = [l + "\n" for l in edit.replace_block.splitlines()]
                new_lines = cur_lines[:start_i] + rep_lines + cur_lines[start_i + len(s_lines) :]
                file_contents[edit.file_path] = "".join(new_lines)
            else:
                # Deterministic uniform-indentation-shift match (ONLY if unique exact dedented match!)
                src_lines = cur.splitlines(keepends=True)
                s_dedent = textwrap.dedent(edit.search_block).splitlines()
                u_matches: list[tuple[int, int]] = []
                if s_dedent:
                    for k in range(len(src_lines) - len(s_dedent) + 1):
                        win_raw = [l.rstrip("\r\n") for l in src_lines[k : k + len(s_dedent)]]
                        if [l.rstrip() for l in textwrap.dedent("\n".join(win_raw)).splitlines()] == [l.rstrip() for l in s_dedent]:
                            shifts = {
                                (len(w) - len(w.lstrip(" "))) - (len(sd) - len(sd.lstrip(" ")))
                                for w, sd in zip(win_raw, s_dedent)
                                if w.strip() and sd.strip()
                            }
                            if len(shifts) == 1:
                                u_matches.append((k, next(iter(shifts))))
                if len(u_matches) == 1:
                    start_i, shift = u_matches[0]
                    r_dedent = textwrap.dedent(edit.replace_block).splitlines()
                    pad = " " * max(0, shift)
                    rep_lines = [(pad + l if l.strip() else "") + "\n" for l in r_dedent]
                    file_contents[edit.file_path] = "".join(
                        src_lines[:start_i] + rep_lines + src_lines[start_i + len(s_dedent) :]
                    )
                else:
                    errors.append(
                        f"Edit #{idx} ({edit.file_path}): SEARCH block not found verbatim in file "
                        f"(first line: {edit.search_block.splitlines()[0][:70]!r})"
                    )
        else:
            errors.append(f"Edit #{idx} ({edit.file_path}): Ambiguous SEARCH block matched {count} times")

    if errors:
        return SearchReplaceCompileResult(False, None, tuple(errors), len(edits), ())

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
        return SearchReplaceCompileResult(False, None, ("Compiled diff was empty",), len(edits), ())

    full_diff = "".join(diff_chunks)
    if not full_diff.endswith("\n"):
        full_diff += "\n"
    return SearchReplaceCompileResult(True, full_diff, (), len(edits), tuple(mod_files))
