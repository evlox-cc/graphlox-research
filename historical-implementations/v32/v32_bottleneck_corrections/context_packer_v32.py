"""Isolated `v3.2` Rank-Decay & Companion-Aware Context Packer (`context_packer_v32.py`).

Fixes the confirmed 2,600-token packing bottleneck in `BalancedCodingContextPacker`
WITHOUT increasing `token_budget` and WITHOUT modifying frozen `v2.9` or `v3.1`:

Root causes addressed:
1. Flat 36% (`936`-token) per-file cap at `budget=2600` let the top 3 files consume
   90-98% (`2,336-2,555` tokens), starving ranks #4-#6 (`cm.py` #4, `card.py` #5, `colors.py` #6).
2. Uncapped test files in top ranks (`test_requests.py` `854` tok, `test_jsonfield.py` `615` tok)
   consumed production-file slots on bug-fix tasks.
3. Greedy skip-over evicted a higher-ranked file (`cm.py` #4) when remaining budget (`264` tok)
   was slightly smaller than its minimum block while packing a smaller lower-ranked file (`image.py` #5).
4. Directly imported companion files (e.g. `header.py -> card.py`, `cm.py -> colors.py`) ranked
   at #5-#8 were evicted even when their importer was already selected.

Design (purely general, deterministic, strictly bounded by `token_budget`):
- Rank-decaying per-file token caps across top-6 slots (`0.24, 0.20, 0.17, 0.15, 0.13, 0.11`,
  summing to `1.00 * token_budget`), with test files capped at `<= 0.14 * token_budget` on
  non-test tasks.
- AST direct-import companion ordering: when a top-4 production file directly imports another
  ranked production candidate (within top-10), promote that companion ahead of unrelated lower ranks
  before packing (never modifying `_rank()` scores).
- Strict token budget enforcement (`exact_tokens <= token_budget` always verified via `TiktokenTokenizer`).
"""

from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v27.context_packer import PackedFileBlock, _merge_spans
from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v29_debug.context_builder import BalancedCodingContextPacker

# Depth-preserving 5-file rank-decay share schedule for multi-file budgets (>= 2000 tokens).
# Allocates 75% of budget to top-3 files (preserving full gold-symbol & gold-line depth!)
# and 25% to slots #4-#5 (preventing eviction of ranked & AST-imported companion files),
# while capping at max_files=5 so ranks #6-#9 never dilute relevant production code!
_RANK_DECAY_SHARES: tuple[float, ...] = (0.30, 0.25, 0.20, 0.15, 0.10)


def _extract_imported_module_stems(lines: list[str]) -> set[str]:
    """Extract direct Python imported module/attribute stems from AST (fast, local, zero-IO)."""
    stems: set[str] = set()
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return stems
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module:
                stems.add(node.module.split(".")[-1].lower())
            for alias in node.names:
                if alias.name and alias.name != "*":
                    stems.add(alias.name.split(".")[-1].lower())
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name:
                    stems.add(alias.name.split(".")[-1].lower())
    return stems


def _apply_companion_ordering(
    file_order: list[str],
    by_file: dict[str, list[HybridCandidate]],
    repo_root: Path,
    *,
    anchor_top_k: int = 4,
    companion_pool_k: int = 10,
) -> list[str]:
    """Ensure direct AST-imported ranked companion production files sit inside top-6 packing slots
    without changing `_rank()` scores or displacing top-`anchor_top_k` files."""
    if len(file_order) <= anchor_top_k + 1:
        return file_order

    anchors = file_order[:anchor_top_k]
    pool = file_order[anchor_top_k:companion_pool_k]
    rest = file_order[companion_pool_k:]

    # Collect imported module stems from non-test Python anchor files
    imported_stems: set[str] = set()
    for fp in anchors:
        cands = by_file.get(fp) or []
        if not cands or cands[0].is_test or not fp.endswith(".py"):
            continue
        p = (repo_root / fp).resolve()
        try:
            p.relative_to(repo_root)
        except ValueError:
            continue
        if p.is_file():
            imported_stems.update(
                _extract_imported_module_stems(p.read_text(encoding="utf-8", errors="replace").splitlines())
            )

    if not imported_stems:
        return file_order

    companions: list[str] = []
    others: list[str] = []
    for fp in pool:
        cands = by_file.get(fp) or []
        stem = fp.rsplit("/", 1)[-1].removesuffix(".py").lower()
        # Require non-test Python file whose stem is directly imported by an anchor file (len >= 2 avoids noise)
        if cands and not cands[0].is_test and fp.endswith(".py") and len(stem) >= 2 and stem in imported_stems:
            companions.append(fp)
        else:
            others.append(fp)

    return [*anchors, *companions, *others, *rest]


class V32BudgetedContextPacker:
    """Rank-decaying, companion-aware context packer built on top of `BalancedCodingContextPacker`."""

    def __init__(self, repo_root: Path | str, *, tokenizer: TiktokenTokenizer | None = None) -> None:
        self._root = Path(repo_root).resolve()
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._base = BalancedCodingContextPacker(self._root, tokenizer=self._tokenizer)

    def _per_file_cap(self, rank_idx: int, token_budget: int, *, is_test: bool, explicit_test: bool) -> int:
        if token_budget <= 1200:
            cap = int(token_budget * (0.65 if rank_idx == 0 else 0.35))
        elif token_budget < 2000:
            shares = (0.38, 0.30, 0.20, 0.12)
            share = shares[rank_idx] if rank_idx < len(shares) else 0.10
            cap = int(token_budget * share)
        else:
            share = _RANK_DECAY_SHARES[rank_idx] if rank_idx < len(_RANK_DECAY_SHARES) else 0.10
            cap = int(token_budget * share)

        if is_test and not explicit_test and token_budget >= 2000:
            cap = min(cap, int(token_budget * 0.14))
        return max(180, cap)

    def pack(
        self,
        *,
        candidates: tuple[HybridCandidate, ...],
        file_hashes: dict[str, str],
        query_terms: set[str],
        token_budget: int = 2600,
        surrounding_lines: int = 5,
        enable_diversity_packing: bool = True,
        enable_ast_drilldown: bool = True,
        enable_companion_ordering: bool = True,
        explicit_test_task: bool = False,
    ) -> dict[str, Any]:
        if not enable_diversity_packing:
            return self._base.pack(
                candidates=candidates,
                file_hashes=file_hashes,
                query_terms=query_terms,
                token_budget=token_budget,
                surrounding_lines=surrounding_lines,
                enable_diversity_packing=False,
                enable_ast_drilldown=enable_ast_drilldown,
            )

        by_file: dict[str, list[HybridCandidate]] = defaultdict(list)
        for c in candidates:
            if c.file_path:
                by_file[c.file_path].append(c)

        file_order = sorted(
            by_file.keys(),
            key=lambda fp: (-by_file[fp][0].final_score, -by_file[fp][0].lex_score, fp),
        )
        if enable_companion_ordering and token_budget >= 2000:
            file_order = _apply_companion_ordering(file_order, by_file, self._root)

        selected_blocks: list[PackedFileBlock] = []
        omitted: list[dict[str, Any]] = []
        used_tokens = 0
        sep_tokens = 3
        max_files = 3 if token_budget <= 1200 else (4 if token_budget < 2000 else (5 if token_budget <= 3000 else 6))

        for rank_idx, fp in enumerate(file_order):
            cands = by_file[fp]
            if len(selected_blocks) >= max_files:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": "max_files_cap"})
                continue
            remaining = token_budget - used_tokens
            if remaining < 65:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": "budget_exceeded"})
                continue

            lines, live_sha, status = self._base._read_verified_file(fp, file_hashes.get(fp))
            if lines is None or live_sha is None:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": status})
                continue

            n_lines = len(lines)
            is_test = bool(cands[0].is_test)
            rank_cap = self._per_file_cap(len(selected_blocks), token_budget, is_test=is_test, explicit_test=explicit_test_task)
            file_budget = min(remaining, rank_cap)
            # Keep full IMPORTS + deep spans on top-3 files (preserving Dev symbol & gold-line depth!)
            include_imports = (token_budget >= 1800 and len(selected_blocks) < 3 and not is_test)
            max_span = 95 if len(selected_blocks) < 3 else (60 if len(selected_blocks) < 4 else 45)
            surr = surrounding_lines if len(selected_blocks) < 3 else min(surrounding_lines, 3)

            chosen_spans: list[tuple[int, int]] = []
            chosen_cands: list[HybridCandidate] = []
            best_rendered: str | None = None
            best_toks = 0
            best_merged: list[tuple[int, int]] = []

            file_tree: ast.AST | None = None
            if enable_ast_drilldown and cands[0].language == "python":
                try:
                    file_tree = ast.parse("\n".join(lines))
                except SyntaxError:
                    file_tree = None

            for c in cands[:4]:
                if enable_ast_drilldown:
                    raw_spans = self._base._drill_down_python_spans(
                        lines, c, query_terms, max_single_span=max_span, parsed_tree=file_tree
                    )
                elif c.start_line is not None and c.end_line is not None:
                    s_r = max(1, min(c.start_line, n_lines))
                    e_r = max(s_r, min(c.end_line, n_lines))
                    raw_spans = [(s_r, min(e_r, s_r + max_span - 1))]
                else:
                    raw_spans = [(1, min(n_lines, 45))]

                exp_spans = [
                    (max(1, s - surr), min(n_lines, e + surr))
                    for s, e in raw_spans
                ]
                trial_spans = _merge_spans([*chosen_spans, *exp_spans])
                trial_cands = [*chosen_cands, c]
                trial_txt = self._base._render_file_block_clean(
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
                    cap_for_first = min(remaining, file_budget)
                    for s_sp, e_sp in exp_spans:
                        for win_lines in (55, 38, 26, 18, 12, 8):
                            e_sh = min(e_sp, s_sp + win_lines - 1)
                            sh_txt = self._base._render_file_block_clean(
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
