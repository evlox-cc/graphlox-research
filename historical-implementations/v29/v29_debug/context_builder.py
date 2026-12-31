"""Balanced AST-Aware Context Packer (`SD-01` Fix).

Resolves the 4K file-recall regression observed in `v28-coding-reliability-candidate-01`
(`54.5% -> 46.6%` across N=80 due to `per_file_cap=0.48`) while preserving AST class/file
drill-down (`RC-CODE-02A`) so BOTH file recall AND exact gold-symbol source-line coverage
improve simultaneously across 2K and 4K budgets!
"""

from __future__ import annotations

import ast
import hashlib
from collections import defaultdict
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.security import redact_secrets
from graphlox.product.v27.context_packer import (
    PackedFileBlock,
    _extract_file_imports,
    _find_enclosing_class_line,
    _merge_spans,
)
from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v27.lexical_index import tokenize_code


class BalancedCodingContextPacker:
    """Balanced multi-file + AST method drill-down context packer (`SD-01`)."""

    def __init__(self, repo_root: Path | str, *, tokenizer: TiktokenTokenizer | None = None) -> None:
        self._root = Path(repo_root).resolve()
        self._tokenizer = tokenizer or TiktokenTokenizer()

    def _read_verified_file(
        self, rel_path: str, expected_sha256: str | None
    ) -> tuple[list[str] | None, str | None, str]:
        disk_path = (self._root / rel_path).resolve()
        try:
            disk_path.relative_to(self._root)
        except ValueError:
            return None, None, "path_traversal_rejected"
        if not disk_path.is_file():
            return None, None, "stale_or_unavailable"
        raw = disk_path.read_bytes()
        live_sha = hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None and live_sha != expected_sha256:
            return None, live_sha, "stale_or_unavailable"
        lines = raw.decode("utf-8", errors="replace").splitlines()
        return (lines, live_sha, "ok") if lines else (None, live_sha, "stale_or_unavailable")

    @staticmethod
    def _drill_down_python_spans(
        lines: list[str],
        cand: HybridCandidate,
        query_terms: set[str],
        *,
        max_single_span: int = 100,
        parsed_tree: ast.AST | None = None,
    ) -> list[tuple[int, int]]:
        """Drill down cleanly into CLASS/FILE nodes without blowing the per-file token budget."""
        n_lines = len(lines)
        if cand.language != "python":
            if cand.start_line is not None and cand.end_line is not None:
                s = max(1, min(cand.start_line, n_lines))
                e = max(s, min(cand.end_line, n_lines))
                return [(s, min(e, s + max_single_span - 1))]
            return [(1, min(n_lines, 60))]

        tree = parsed_tree
        if tree is None:
            try:
                tree = ast.parse("\n".join(lines))
            except SyntaxError:
                if cand.start_line is not None and cand.end_line is not None:
                    s = max(1, min(cand.start_line, n_lines))
                    e = max(s, min(cand.end_line, n_lines))
                    return [(s, min(e, s + max_single_span - 1))]
                return [(1, min(n_lines, 60))]

        def _score_ast_node(node: ast.AST) -> float:
            s = getattr(node, "lineno", 1)
            e = getattr(node, "end_lineno", s)
            name = getattr(node, "name", "")
            name_toks = set(tokenize_code(name))
            body_txt = "\n".join(lines[s - 1 : min(e, s + 70)])
            body_toks = set(tokenize_code(body_txt))
            if not query_terms:
                return 0.0
            return 3.0 * len(name_toks & query_terms) + 1.0 * len(body_toks & query_terms)

        # Case 1: CLASS candidate -> compact class def line + __init__ + top matching method (skip 90L docstring!)
        if cand.node_kind == "class" and cand.start_line is not None:
            target_cls: ast.ClassDef | None = None
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and abs(node.lineno - cand.start_line) <= 3:
                    target_cls = node
                    break
            if target_cls is not None:
                cs = target_cls.lineno
                ce = getattr(target_cls, "end_lineno", cs)
                if (ce - cs + 1) <= max_single_span:
                    return [(cs, ce)]
                methods = [
                    m for m in target_cls.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                chosen: list[tuple[int, int]] = [(cs, min(ce, cs + 3))]
                init_m = next((m for m in methods if m.name == "__init__"), None)
                if init_m is not None:
                    is_, ie = init_m.lineno, getattr(init_m, "end_lineno", init_m.lineno)
                    chosen.append((is_, min(ie, is_ + 55)))
                scored_m = sorted(
                    ((_score_ast_node(m), m) for m in methods if m.name != "__init__"),
                    key=lambda x: (-x[0], x[1].lineno),
                )
                for sc, m in scored_m[:2]:
                    if sc >= 2.0 or len(chosen) < 2:
                        ms, me = m.lineno, getattr(m, "end_lineno", m.lineno)
                        chosen.append((ms, min(me, ms + 55)))
                return _merge_spans(chosen)

        # Case 2: FILE node -> top query-matching functions instead of L1-18 license header
        if cand.node_kind == "file":
            funcs = [
                n for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            if funcs and query_terms:
                scored = sorted(
                    ((_score_ast_node(fn), fn) for fn in funcs),
                    key=lambda x: (-x[0], getattr(x[1], "lineno", 0)),
                )
                if scored and scored[0][0] >= 2.0:
                    chosen = []
                    for sc, fn in scored[:2]:
                        if sc >= 2.0:
                            fs = getattr(fn, "lineno", 1)
                            fe = getattr(fn, "end_lineno", fs)
                            chosen.append((fs, min(fe, fs + 65)))
                    if chosen:
                        return _merge_spans(chosen)

        # Case 3: Function/Method -> complete body up to max_single_span
        if cand.start_line is not None:
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    ns = node.lineno
                    ne = getattr(node, "end_lineno", ns)
                    if ns <= cand.start_line <= ne and (cand.start_line - ns) <= 12:
                        return [(ns, min(ne, ns + max_single_span - 1))]

        if cand.start_line is not None and cand.end_line is not None:
            s = max(1, min(cand.start_line, n_lines))
            e = max(s, min(cand.end_line, n_lines))
            return [(s, min(e, s + max_single_span - 1))]
        return [(1, min(n_lines, 55))]

    def _render_file_block_clean(
        self,
        *,
        file_path: str,
        language: str,
        live_sha: str,
        lines: list[str],
        cands: list[HybridCandidate],
        merged_spans: list[tuple[int, int]],
        include_imports: bool,
    ) -> str:
        top = cands[0]
        sym_labels = list(dict.fromkeys(c.qualified_name for c in cands))[:6]
        span_lbl = ", ".join(f"L{s}-{e}" for s, e in merged_spans)

        covered_set: set[int] = set()
        for s, e in merged_spans:
            covered_set.update(range(s, e + 1))
        enclosing_notes: list[str] = []
        for s_ln, _ in merged_spans:
            cls_hdr = _find_enclosing_class_line(lines, s_ln)
            if cls_hdr is not None and cls_hdr[0] not in covered_set:
                note = f"L{cls_hdr[0]}: {cls_hdr[1].strip()}"
                if note not in enclosing_notes:
                    enclosing_notes.append(note)

        enc_part = f" | ENCLOSING: {'; '.join(enclosing_notes)}" if enclosing_notes else ""
        header = (
            f"FILE: {file_path} ({language}) | LINES: {span_lbl} | PROVENANCE: disk_verified | "
            f"FRESH: True | SHA256: {live_sha[:12]} | SCORE: {top.final_score:.3f} "
            f"(lex={top.lex_score:.2f}, graph={top.graph_score:.2f})\n"
            f"SYMBOLS: {', '.join(sym_labels)}{enc_part} | REASON: {top.reason}"
        )
        body_parts: list[str] = [header]

        if include_imports:
            imps = [(ln, txt) for ln, txt in _extract_file_imports(lines) if ln not in covered_set]
            if imps:
                body_parts.append("IMPORTS:")
                body_parts.extend(f"{ln:4d} | {txt}" for ln, txt in imps[:12])

        for s_ln, e_ln in merged_spans:
            body_parts.append(f"SOURCE (lines {s_ln}-{e_ln}):")
            for ln in range(s_ln, e_ln + 1):
                body_parts.append(f"{ln:4d} | {redact_secrets(lines[ln - 1])}")

        return "\n".join(body_parts)

    def pack(
        self,
        *,
        candidates: tuple[HybridCandidate, ...],
        file_hashes: dict[str, str],
        query_terms: set[str],
        token_budget: int = 4000,
        surrounding_lines: int = 6,
        enable_diversity_packing: bool = True,
        enable_ast_drilldown: bool = True,
    ) -> dict[str, Any]:
        by_file: dict[str, list[HybridCandidate]] = defaultdict(list)
        for c in candidates:
            if c.file_path:
                by_file[c.file_path].append(c)

        file_order = sorted(
            by_file.keys(),
            key=lambda fp: (-by_file[fp][0].final_score, -by_file[fp][0].lex_score, fp),
        )

        # SD-01 Balanced caps: preserve multi-file recall at 2K & 4K while giving each file drilled-down bodies!
        if not enable_diversity_packing:
            per_file_cap = token_budget
            max_span = 120
        elif token_budget <= 700:
            per_file_cap = int(token_budget * 0.95)
            max_span = 60
        elif token_budget <= 1200:
            per_file_cap = int(token_budget * 0.85)
            max_span = 80
        elif token_budget <= 2500:
            per_file_cap = int(token_budget * 0.56)
            max_span = 100
        else:
            per_file_cap = int(token_budget * 0.36)
            max_span = 95

        selected_blocks: list[PackedFileBlock] = []
        omitted: list[dict[str, Any]] = []
        used_tokens = 0
        include_imports = token_budget >= 1500
        sep_tokens = 3

        for fp in file_order:
            cands = by_file[fp]
            remaining = token_budget - used_tokens
            if remaining < 65:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": "budget_exceeded"})
                continue

            lines, live_sha, status = self._read_verified_file(fp, file_hashes.get(fp))
            if lines is None or live_sha is None:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": status})
                continue

            n_lines = len(lines)
            file_budget = min(remaining, max(220, per_file_cap))
            chosen_spans: list[tuple[int, int]] = []
            chosen_cands: list[HybridCandidate] = []
            best_rendered: str | None = None
            best_toks = 0
            best_merged: list[tuple[int, int]] = []

            file_tree: ast.AST | None = None
            if enable_ast_drilldown and cands and cands[0].language == "python":
                try:
                    file_tree = ast.parse("\n".join(lines))
                except SyntaxError:
                    file_tree = None

            for c in cands[:6]:
                if enable_ast_drilldown:
                    raw_spans = self._drill_down_python_spans(
                        lines, c, query_terms, max_single_span=max_span, parsed_tree=file_tree
                    )
                elif c.start_line is not None and c.end_line is not None:
                    s_r = max(1, min(c.start_line, n_lines))
                    e_r = max(s_r, min(c.end_line, n_lines))
                    raw_spans = [(s_r, min(e_r, s_r + max_span - 1))]
                else:
                    raw_spans = [(1, min(n_lines, 55))]

                exp_spans = [
                    (max(1, s - surrounding_lines), min(n_lines, e + surrounding_lines))
                    for s, e in raw_spans
                ]
                trial_spans = _merge_spans([*chosen_spans, *exp_spans])
                trial_cands = [*chosen_cands, c]
                trial_txt = self._render_file_block_clean(
                    file_path=fp, language=c.language, live_sha=live_sha, lines=lines,
                    cands=trial_cands, merged_spans=trial_spans, include_imports=include_imports,
                )
                needed = self._tokenizer.count_tokens(trial_txt) + (sep_tokens if selected_blocks else 0)
                if needed <= file_budget and (used_tokens + needed) <= token_budget:
                    chosen_spans.extend(exp_spans)
                    chosen_cands.append(c)
                    best_rendered = trial_txt
                    best_toks = needed
                    best_merged = trial_spans
                elif not chosen_cands:
                    fitted = False
                    # Prefer fitting drilled-down spans cleanly within `file_budget` (NOT `remaining`!)
                    cap_for_first = min(remaining, file_budget)
                    for s_sp, e_sp in exp_spans:
                        for win_lines in (80, 55, 38, 24, 14):
                            e_sh = min(e_sp, s_sp + win_lines - 1)
                            sh_txt = self._render_file_block_clean(
                                file_path=fp, language=c.language, live_sha=live_sha, lines=lines,
                                cands=[c], merged_spans=[(s_sp, e_sh)], include_imports=False,
                            )
                            sh_need = self._tokenizer.count_tokens(sh_txt) + (sep_tokens if selected_blocks else 0)
                            if sh_need <= cap_for_first and (used_tokens + sh_need) <= token_budget:
                                chosen_spans = [(s_sp, e_sh)]
                                chosen_cands = [c]
                                best_rendered = sh_txt
                                best_toks = sh_need
                                best_merged = [(s_sp, e_sh)]
                                fitted = True
                                break
                        if fitted:
                            break
                    break
                else:
                    break

            if best_rendered is not None and chosen_cands:
                top_c = chosen_cands[0]
                selected_blocks.append(
                    PackedFileBlock(
                        file_path=fp, language=top_c.language, file_sha256=live_sha, is_fresh=True,
                        top_score=top_c.final_score, lex_score=top_c.lex_score, graph_score=top_c.graph_score,
                        symbols=tuple(dict.fromkeys(c.qualified_name for c in chosen_cands)),
                        node_ids=tuple(dict.fromkeys(c.node_id for c in chosen_cands)),
                        spans=tuple(best_merged), reason=top_c.reason, rendered_text=best_rendered, tokens=best_toks,
                    )
                )
                used_tokens += best_toks
            else:
                omitted.append({"node_id": cands[0].node_id, "qualified_name": cands[0].qualified_name, "file_path": fp, "reason": "budget_exceeded"})

        while selected_blocks:
            rendered = "\n---\n".join(b.rendered_text for b in selected_blocks)
            exact_tokens = self._tokenizer.count_tokens(rendered)
            if exact_tokens <= token_budget:
                break
            popped = selected_blocks.pop()
            omitted.append({"node_id": popped.node_ids[0], "qualified_name": popped.symbols[0], "file_path": popped.file_path, "reason": "budget_exceeded"})
        else:
            rendered, exact_tokens = "", 0

        snippets: list[dict[str, Any]] = []
        for blk in selected_blocks:
            snippets.extend(blk.to_snippet_dicts())

        return {
            "selected_blocks": selected_blocks,
            "ranked_files": [b.file_path for b in selected_blocks],
            "selected_files": sorted({b.file_path for b in selected_blocks}),
            "selected_snippets": snippets,
            "omitted": omitted,
            "rendered_context": rendered,
            "tokens_used": exact_tokens,
            "remaining_budget": max(0, token_budget - exact_tokens),
        }
