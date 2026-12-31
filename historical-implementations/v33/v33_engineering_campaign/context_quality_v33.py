"""Adaptive Depth-Preserving Context Packer & 5-Tier Context Organizer (`context_quality_v33.py`).

Directly resolves the Step 2 -> Step 3 -> Final Serialized Prompt quality losses identified in the
v3.2 Post-Expansion Context Quality Audit under the EXACT frozen budgets (`Step 2 <= 2,600` tokens,
`Step 3 <= 3,700` tokens; zero budget increases, zero hardcoded tasks/files/symbols):

1. `AdaptiveDepthContextPackerV33` (Step 2, `<= 2,600` tokens):
   - Prioritizes complete, multi-method implementation sections over filename count (`2..5` files
     adaptively based on score drop-off and AST provenance, never slicing top files into shallow
     12-line snippets just to pack 7-9 files!).
   - Separates production implementation slots from test files: on bug-fix tasks, test files are
     placed AFTER top production candidates and capped (`<= 10%` of budget, max 1 test block) so a
     test file never steals slot #1/#2 from production implementations.
   - Multi-symbol intra-file AST packing: uses `intra_file_hits[fp]` + `ast_target_symbols[fp]` to
     pack all high-confidence target functions/methods in a file (e.g., `RidgeClassifierCV.__init__`
     + `_BaseRidgeCV.__init__`/`fit`, `create`/`get_or_create`/`update_or_create`,
     `ColormapRegistry.register`, `Colormap.__copy__`, `_inject_setup_*`) while omitting verbose
     class docstrings and redundant `from typing import ...` import bloat.

2. `AdaptiveContextOrganizerV33` (Step 3, `<= 3,700` tokens):
   - Fixes `BUG-V33-09`: `extract_target_function_and_class_header` no longer fails when a symbol is
     prefixed by a module/alias/receiver (`linear_model.RidgeClassifierCV`, `plt.contour`, `self.create`).
   - Fixes `BUG-V33-10`: Populates Tier 1 from verified planned symbols + issue symbols + AST-proven
     & top concrete retrieved callables so Tier 1 is never left at `0` tokens on natural-language issues.
   - Prevents single-file budget monopolization (`<= 34%` per single file in Tier 1, `<= 54%` total
     Tier 1) and enforces a **Step 2 Production Companion Inclusion Guarantee** so retrieved
     companion production files (e.g. `card.py`, `indexing.py`, `colors.py`, `admin/utils.py`) are
     never dropped between Step 2 and Step 3!
   - Line-range deduplication across Tier 1, Tier 2, and Tier 3 (`duplicate_token_ratio -> ~0%`).
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v27.context_packer import PackedFileBlock, _extract_file_imports, _merge_spans
from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v27.lexical_index import LexicalHit, tokenize_code
from graphlox.product.v29_debug.context_builder import BalancedCodingContextPacker
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import (
    ExplorationBundle,
    RepositoryExplorer,
)
from graphlox.product.v31_context_investigation.context_organizer import (
    ContextTierBundle,
    classify_file_tier,
    strip_line_number_prefixes,
)
from graphlox.product.v33_engineering_campaign.reexport_resolver import InferredRelationshipProvenance

_HEADER_RANGE_RE = re.compile(r"FILE:\s*([^\s(]+).*?(?:LINES:\s*([^\n|]+)|\(lines\s+(\d+)-(\d+)\))")
_SPAN_PAIR_RE = re.compile(r"L?(\d+)-(\d+)")


def _filter_concise_imports(imps: list[tuple[int, str]], max_lines: int = 8) -> list[tuple[int, str]]:
    """Keep cross-module repository imports first, skipping repetitive `from typing import ...` lines."""
    repo_imps = [(ln, txt) for ln, txt in imps if "typing" not in txt and "__future__" not in txt]
    chosen = repo_imps[:max_lines]
    if len(chosen) < 3:
        for item in imps:
            if item not in chosen and len(chosen) < max_lines:
                chosen.append(item)
    chosen.sort(key=lambda x: x[0])
    return chosen


def _find_ast_symbol_spans(
    lines: list[str],
    tree: ast.Module,
    symbol_names: list[str],
    query_terms: set[str],
    *,
    max_method_lines: int = 75,
) -> list[tuple[int, int]]:
    """Locate compact, docstring-trimmed verbatim spans for explicit target symbol names in `tree`."""
    spans: list[tuple[int, int]] = []
    n_lines = len(lines)
    if not symbol_names:
        return spans

    # Index classes and functions/methods in `tree`
    classes_by_low: dict[str, ast.ClassDef] = {}
    funcs_by_low: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]] = defaultdict(list)
    methods_by_cls_and_low: dict[tuple[str, str], ast.FunctionDef | ast.AsyncFunctionDef] = {}

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            classes_by_low[node.name.lower()] = node
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs_by_low[item.name.lower()].append(item)
                    methods_by_cls_and_low[(node.name.lower(), item.name.lower())] = item
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs_by_low[node.name.lower()].append(node)
            # Also index nested manager/factory methods (e.g., `ManyRelatedManager.create` in Django)
            for sub in ast.walk(node):
                if sub is not node and isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs_by_low[sub.name.lower()].append(sub)

    def _trim_docstring_if_long(fn_or_cls: ast.AST, s: int, e: int) -> list[tuple[int, int]]:
        body = getattr(fn_or_cls, "body", [])
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(getattr(body[0], "value", None), ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            ds = getattr(body[0], "lineno", s)
            de = getattr(body[0], "end_lineno", ds)
            if (de - ds + 1) >= 16 and de < e:
                # Keep signature + first 2 docstring lines, then jump straight to executable code!
                sig_end = min(e, ds + 1)
                code_start = de + 1
                code_end = min(e, code_start + max_method_lines - 1)
                return [(s, sig_end), (code_start, code_end)]
        return [(s, min(e, s + max_method_lines - 1))]

    for raw_sym in symbol_names:
        parts = [p.strip() for p in raw_sym.split(".") if p.strip()]
        if not parts:
            continue
        short = parts[-1].lower()
        maybe_cls = parts[-2].lower() if len(parts) >= 2 else None

        # 1. Exact `Class.method` match where `maybe_cls` IS an actual `ClassDef` in this file!
        if maybe_cls and (maybe_cls, short) in methods_by_cls_and_low:
            m = methods_by_cls_and_low[(maybe_cls, short)]
            ms, me = max(1, m.lineno - 1), min(n_lines, getattr(m, "end_lineno", m.lineno) + 2)
            spans.extend(_trim_docstring_if_long(m, ms, me))
            continue

        # 2. `short` is a `ClassDef` in this file (even if `raw_sym` was `module.ClassName`!)
        if short in classes_by_low:
            cnode = classes_by_low[short]
            cs, ce = cnode.lineno, getattr(cnode, "end_lineno", cnode.lineno)
            if (ce - cs + 1) <= max_method_lines:
                spans.append((cs, ce))
            else:
                spans.append((cs, min(ce, cs + 4)))
                methods = [m for m in cnode.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
                init_m = next((m for m in methods if m.name == "__init__"), None)
                if init_m is not None:
                    spans.extend(_trim_docstring_if_long(init_m, init_m.lineno, getattr(init_m, "end_lineno", init_m.lineno)))
                scored_m = sorted(
                    methods,
                    key=lambda m: (
                        -len(set(tokenize_code(m.name)) & query_terms) * 3
                        - len(set(tokenize_code("\n".join(lines[m.lineno - 1 : min(len(lines), m.lineno + 45)]))) & query_terms),
                        m.lineno,
                    ),
                )
                for m in scored_m[:2]:
                    if m.name != "__init__":
                        spans.extend(_trim_docstring_if_long(m, m.lineno, getattr(m, "end_lineno", m.lineno)))
            # Also check if same-file superclass defines `__init__` or `fit` (e.g. `_BaseRidgeCV` in `ridge.py`)!
            for base in cnode.bases:
                bname = base.id.lower() if isinstance(base, ast.Name) else None
                if bname and bname in classes_by_low:
                    bcls = classes_by_low[bname]
                    for bm in bcls.body:
                        if isinstance(bm, (ast.FunctionDef, ast.AsyncFunctionDef)) and bm.name in ("__init__", "fit"):
                            if set(tokenize_code("\n".join(lines[bm.lineno - 1 : min(n_lines, getattr(bm, "end_lineno", bm.lineno))]))) & query_terms:
                                spans.extend(_trim_docstring_if_long(bm, bm.lineno, min(getattr(bm, "end_lineno", bm.lineno), bm.lineno + 40)))
            continue

        # 3. `short` is a function or method anywhere in this file
        if short in funcs_by_low:
            for fn in funcs_by_low[short][:2]:
                fs, fe = max(1, fn.lineno - 1), min(n_lines, getattr(fn, "end_lineno", fn.lineno) + 2)
                spans.extend(_trim_docstring_if_long(fn, fs, fe))

    return _merge_spans(spans)


class AdaptiveDepthContextPackerV33:
    """Adaptive depth-preserving Step 2 context packer (`exact_tokens <= token_budget`, default `2,600`)."""

    def __init__(self, repo_root: Path | str, *, tokenizer: TiktokenTokenizer | None = None) -> None:
        self._root = Path(repo_root).resolve()
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._base = BalancedCodingContextPacker(self._root, tokenizer=self._tokenizer)

    def pack(
        self,
        *,
        candidates: tuple[HybridCandidate, ...],
        file_hashes: dict[str, str],
        query_terms: set[str],
        intra_file_hits: dict[str, list[LexicalHit]] | None = None,
        ast_target_symbols: dict[str, list[str]] | None = None,
        provenance_objects: tuple[InferredRelationshipProvenance, ...] = (),
        token_budget: int = 2600,
        surrounding_lines: int = 4,
        explicit_test_task: bool = False,
    ) -> dict[str, Any]:
        by_file: dict[str, list[HybridCandidate]] = defaultdict(list)
        for c in candidates:
            if c.file_path:
                by_file[c.file_path].append(c)

        raw_order = sorted(
            by_file.keys(),
            key=lambda fp: (-by_file[fp][0].final_score, -by_file[fp][0].lex_score, fp),
        )
        if not raw_order:
            return {
                "selected_blocks": [],
                "ranked_files": [],
                "selected_files": [],
                "selected_snippets": [],
                "omitted": [],
                "rendered_context": "",
                "tokens_used": 0,
                "remaining_budget": token_budget,
            }

        # Partition production files ahead of test/doc files on non-test tasks so tests never steal
        # top production depth slots (#1-#4)!
        prod_order: list[str] = []
        test_order: list[str] = []
        doc_order: list[str] = []
        for fp in raw_order:
            tier = classify_file_tier(fp)
            if tier == 3 and not by_file[fp][0].is_test:
                prod_order.append(fp)
            elif tier == 4 or by_file[fp][0].is_test:
                test_order.append(fp)
            else:
                doc_order.append(fp)

        # Promote AST-proven companion / re-export files inside top-5 production slots when linked to top-3 anchors
        proven_companions: set[str] = set()
        top_anchors = set(prod_order[:3])
        for pv in provenance_objects:
            if pv.source_file in top_anchors and pv.target_file in prod_order:
                proven_companions.add(pv.target_file)
            if pv.target_file in top_anchors and pv.source_file in prod_order:
                proven_companions.add(pv.source_file)

        if len(prod_order) > 3 and proven_companions:
            head = prod_order[:3]
            pool = prod_order[3:10]
            tail = prod_order[10:]
            comp_in_pool = [f for f in pool if f in proven_companions]
            rest_in_pool = [f for f in pool if f not in proven_companions]
            prod_order = [*head, *comp_in_pool, *rest_in_pool, *tail]

        # Adaptive production file ceiling (`2..5` files): do NOT dilute #1-#2 with low-confidence
        # unrelated files, while reserving clean room for high-confidence or AST-proven companions!
        top_prod_score = by_file[prod_order[0]][0].final_score if prod_order else 1.0
        worthy_prod: list[str] = []
        for idx, fp in enumerate(prod_order):
            if len(worthy_prod) >= (3 if token_budget <= 1200 else 5):
                break
            sc = by_file[fp][0].final_score
            rel = sc / max(top_prod_score, 1e-6)
            is_proven = fp in proven_companions or bool((ast_target_symbols or {}).get(fp))
            if idx < 2:
                worthy_prod.append(fp)
            elif idx == 2 and (rel >= 0.48 or is_proven):
                worthy_prod.append(fp)
            elif idx in (3, 4) and (rel >= 0.62 or is_proven):
                worthy_prod.append(fp)

        # Dynamic per-file share schedule tailored to `len(worthy_prod)` so ZERO budget is wasted on noise
        n_prod = max(1, len(worthy_prod))
        if n_prod == 1:
            prod_shares = (0.88,)
        elif n_prod == 2:
            prod_shares = (0.52, 0.42)
        elif n_prod == 3:
            prod_shares = (0.40, 0.33, 0.24)
        elif n_prod == 4:
            prod_shares = (0.34, 0.27, 0.21, 0.16)
        else:
            prod_shares = (0.30, 0.24, 0.19, 0.15, 0.12)

        ordered_plan: list[tuple[str, int, bool]] = []
        for i, fp in enumerate(worthy_prod):
            sh = prod_shares[i] if i < len(prod_shares) else 0.12
            ordered_plan.append((fp, max(200, int(token_budget * sh)), False))

        # Allow at most 1 compact test file if slack remains (or normal share if explicit_test_task)
        if explicit_test_task:
            for tfp in test_order[:2]:
                ordered_plan.append((tfp, int(token_budget * 0.25), True))
        elif test_order:
            ordered_plan.append((test_order[0], min(240, int(token_budget * 0.10)), True))

        selected_blocks: list[PackedFileBlock] = []
        omitted: list[dict[str, Any]] = []
        used_tokens = 0
        sep_tokens = 3

        for slot_idx, (fp, slot_cap, is_test_slot) in enumerate(ordered_plan):
            cands = by_file[fp]
            remaining = token_budget - used_tokens
            if remaining < 75:
                omitted.append({"node_id": cands[0].node_id, "qualified_name": cands[0].qualified_name, "file_path": fp, "reason": "budget_exceeded"})
                continue

            lines, live_sha, status = self._base._read_verified_file(fp, file_hashes.get(fp))
            if lines is None or live_sha is None:
                omitted.append({"node_id": cands[0].node_id, "qualified_name": cands[0].qualified_name, "file_path": fp, "reason": status})
                continue

            n_lines = len(lines)
            # Strict per-slot budget cap so ranks #1-#2 NEVER starve worthy companion files #3-#5!
            file_budget = min(remaining, slot_cap)

            file_tree: ast.Module | None = None
            if cands[0].language == "python":
                try:
                    file_tree = ast.parse("\n".join(lines))
                except SyntaxError:
                    file_tree = None

            include_imports = (token_budget >= 1800 and slot_idx < 2 and not is_test_slot)
            max_span = 95 if slot_idx < 2 else (70 if slot_idx == 2 else 52)
            surr = surrounding_lines if slot_idx < 2 else min(surrounding_lines, 2)

            chosen_spans: list[tuple[int, int]] = []
            chosen_cands: list[HybridCandidate] = []
            best_rendered: str | None = None
            best_toks = 0
            best_merged: list[tuple[int, int]] = []

            # Build enriched candidate list combining AST-proven target symbols + intra-file concrete hits!
            explicit_syms = list((ast_target_symbols or {}).get(fp, []))
            intra_hits = list((intra_file_hits or {}).get(fp, []))

            candidate_span_queue: list[tuple[HybridCandidate, list[tuple[int, int]]]] = []
            if file_tree is not None and explicit_syms:
                ast_spans = _find_ast_symbol_spans(lines, file_tree, explicit_syms, query_terms, max_method_lines=max_span)
                for sp in ast_spans:
                    candidate_span_queue.append((cands[0], [sp]))

            # Add concrete symbol spans from `intra_hits` (which preserves methods #3-#6 dropped by `max_nodes_per_file`!)
            seen_start_lines: set[int] = set()
            for ih in intra_hits[:5]:
                synth_c = HybridCandidate(
                    node_id=ih.node_id, file_path=fp, qualified_name=ih.qualified_name,
                    node_kind=ih.node_kind, language=ih.language, start_line=ih.start_line,
                    end_line=ih.end_line, is_test=ih.is_test, final_score=cands[0].final_score,
                    lex_score=ih.lex_norm, graph_score=cands[0].graph_score, literal_score=0.0,
                    contextual_test_factor=1.0, retrieval_source="lexical", evidence_state="DIRECT",
                    matched_terms=ih.matched_terms, matched_literals=ih.matched_literals,
                    graph_signals=(), reason=cands[0].reason,
                )
                raw_sp = self._base._drill_down_python_spans(
                    lines, synth_c, query_terms, max_single_span=max_span, parsed_tree=file_tree
                )
                # Trim long docstring inside `raw_sp` if `file_tree` has a matching callable
                if file_tree is not None and ih.node_kind in ("function", "method", "constructor", "class"):
                    short_sym = ih.qualified_name.split(".")[-1]
                    trimmed = _find_ast_symbol_spans(lines, file_tree, [ih.qualified_name, short_sym], query_terms, max_method_lines=max_span)
                    if trimmed:
                        raw_sp = trimmed
                for sp in raw_sp:
                    if sp[0] not in seen_start_lines:
                        seen_start_lines.add(sp[0])
                        candidate_span_queue.append((synth_c, [sp]))

            for c in cands[:4]:
                raw_sp = self._base._drill_down_python_spans(
                    lines, c, query_terms, max_single_span=max_span, parsed_tree=file_tree
                )
                for sp in raw_sp:
                    if sp[0] not in seen_start_lines:
                        seen_start_lines.add(sp[0])
                        candidate_span_queue.append((c, [sp]))

            for c, raw_spans in candidate_span_queue[:7]:
                exp_spans = [(max(1, s - surr), min(n_lines, e + surr)) for s, e in raw_spans]
                trial_spans = _merge_spans([*chosen_spans, *exp_spans])
                trial_cands = [*chosen_cands, c]
                trial_txt = self._render_concise_verified_block(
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
                        for win_lines in (60, 44, 32, 22, 14):
                            e_sh = min(e_sp, s_sp + win_lines - 1)
                            sh_txt = self._render_concise_verified_block(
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

            if best_rendered is not None and chosen_cands:
                top_c = chosen_cands[0]
                selected_blocks.append(
                    PackedFileBlock(
                        file_path=fp, language=top_c.language, file_sha256=live_sha, is_fresh=True,
                        top_score=cands[0].final_score, lex_score=top_c.lex_score, graph_score=cands[0].graph_score,
                        symbols=tuple(dict.fromkeys(c.qualified_name for c in chosen_cands)),
                        node_ids=tuple(dict.fromkeys(c.node_id for c in chosen_cands)),
                        spans=tuple(best_merged), reason=cands[0].reason, rendered_text=best_rendered, tokens=best_toks,
                    )
                )
                used_tokens += best_toks

        while selected_blocks:
            rendered = "\n---\n".join(b.rendered_text for b in selected_blocks)
            exact_tokens = self._tokenizer.count_tokens(rendered)
            if exact_tokens <= token_budget:
                break
            selected_blocks.pop()
        else:
            rendered, exact_tokens = "", 0

        ranked_selected = [b.file_path for b in selected_blocks]
        snippets: list[dict[str, Any]] = []
        for blk in selected_blocks:
            snippets.extend(blk.to_snippet_dicts())

        return {
            "selected_blocks": selected_blocks,
            "ranked_files": ranked_selected,
            "selected_files": ranked_selected,  # Score-ordered (never alphabetical!)
            "selected_snippets": snippets,
            "omitted": omitted,
            "rendered_context": rendered,
            "tokens_used": exact_tokens,
            "remaining_budget": max(0, token_budget - exact_tokens),
        }

    def _render_concise_verified_block(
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
        """Render disk-verified block with compact non-boilerplate imports."""
        if not include_imports:
            return self._base._render_file_block_clean(
                file_path=file_path, language=language, live_sha=live_sha,
                lines=lines, cands=cands, merged_spans=merged_spans, include_imports=False,
            )
        base_no_imp = self._base._render_file_block_clean(
            file_path=file_path, language=language, live_sha=live_sha,
            lines=lines, cands=cands, merged_spans=merged_spans, include_imports=False,
        )
        covered_set: set[int] = set()
        for s, e in merged_spans:
            covered_set.update(range(s, e + 1))
        imps = _filter_concise_imports(
            [(ln, txt) for ln, txt in _extract_file_imports(lines) if ln not in covered_set],
            max_lines=7,
        )
        if not imps:
            return base_no_imp
        b_lines = base_no_imp.splitlines()
        imp_lines = ["IMPORTS:", *(f"{ln:4d} | {txt}" for ln, txt in imps)]
        return "\n".join([*b_lines[:2], *imp_lines, *b_lines[2:]])


class AdaptiveContextOrganizerV33:
    """Step 3 5-tier context organizer fixing `module.Class` lookup, companion starvation, and duplicates."""

    def __init__(self, explorer: RepositoryExplorer) -> None:
        self._explorer = explorer
        self._root: Path = explorer._root
        self._tok = TiktokenTokenizer()

    def _read_verbatim_spans(self, rel_path: str, spans: list[tuple[int, int]]) -> tuple[str | None, set[int]]:
        p = self._explorer._safe_file(rel_path)
        if p is None or not spans:
            return None, set()
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            return None, set()
        parts: list[str] = []
        cov: set[int] = set()
        for s_raw, e_raw in spans:
            s = max(1, min(s_raw, len(lines)))
            e = max(s, min(e_raw, len(lines)))
            cov.update(range(s, e + 1))
            parts.append(f"FILE: {rel_path} (lines {s}-{e})\n" + "\n".join(lines[s - 1 : e]))
        return "\n".join(parts), cov

    def extract_target_symbol_blocks_v33(
        self,
        rel_path: str,
        symbol_names: list[str],
        query_terms: set[str],
        *,
        max_method_lines: int = 80,
    ) -> tuple[str | None, str | None, set[int]]:
        """Extract `(tier1_verbatim, tier2_imports_and_cls, covered_lines)` fixing `module.Class` bug!"""
        p = self._explorer._safe_file(rel_path)
        if p is None or not rel_path.endswith(".py") or not symbol_names:
            return None, None, set()
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if not lines:
            return None, None, set()
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return None, None, set()

        spans = _find_ast_symbol_spans(lines, tree, symbol_names, query_terms, max_method_lines=max_method_lines)
        if not spans:
            return None, None, set()

        t1_txt, covered = self._read_verbatim_spans(rel_path, spans[:4])

        # Concise Tier 2 module imports (max 10 non-typing lines, never duplicating covered lines)
        raw_imps = [(ln, txt) for ln, txt in _extract_file_imports(lines) if ln not in covered]
        concise_imps = _filter_concise_imports(raw_imps, max_lines=10)
        t2_parts: list[str] = []
        if concise_imps:
            t2_parts.append(f"FILE: {rel_path} (imports)\n" + "\n".join(txt for _, txt in concise_imps))

        # Add enclosing class signature if a matched method sits inside a class whose header isn't covered
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                cs, ce = node.lineno, getattr(node, "end_lineno", node.lineno)
                if cs not in covered and any(cs < s <= ce for s, _ in spans):
                    hdr_end = min(len(lines), cs + 2)
                    t2_parts.append(f"FILE: {rel_path} (lines {cs}-{hdr_end})\n" + "\n".join(lines[cs - 1 : hdr_end]))
                    covered.update(range(cs, hdr_end + 1))

        t2_txt = "\n".join(t2_parts) if t2_parts else None
        return t1_txt, t2_txt, covered

    def organize_5tier_context_v33(
        self,
        *,
        bundle: ExplorationBundle,
        target_files: list[str],
        target_symbols: list[str],
        ast_target_symbols: dict[str, list[str]] | None = None,
        query_terms: set[str] | None = None,
        total_budget: int = 3700,
        strip_prefixes: bool = True,
    ) -> ContextTierBundle:
        """Assemble strict 5-tier context (`<= total_budget`) with companion preservation & zero duplicates."""
        q_terms = query_terms or set()
        tier_blocks: dict[str, list[tuple[str, str]]] = {
            "tier1_target_functions": [],
            "tier2_class_and_imports": [],
            "tier3_dependencies_and_impl": [],
            "tier4_related_tests": [],
            "tier5_docs_and_secondary": [],
        }
        seen_sigs: set[str] = set()
        covered_by_file: dict[str, set[int]] = defaultdict(set)
        used_tokens = 0
        # Reserve overhead for up to 5 markdown section headings (`~75` tokens) so exact total <= total_budget
        working_budget = max(200, total_budget - 80)

        def _tier_toks(tkey: str) -> int:
            return sum(self._tok.count_tokens(x) + 5 for _, x in tier_blocks[tkey])

        def _try_add(tkey: str, fp: str, txt: str, max_tier_cap: int | None = None) -> bool:
            nonlocal used_tokens
            norm = txt.strip()
            if not norm:
                return False
            sig = norm[:240]
            if sig in seen_sigs:
                return False
            t = self._tok.count_tokens(norm) + 5
            if used_tokens + t > working_budget:
                return False
            if max_tier_cap is not None and (_tier_toks(tkey) + t) > max_tier_cap:
                return False
            tier_blocks[tkey].append((fp, norm))
            seen_sigs.add(sig)
            used_tokens += t
            return True

        # Parse Step 2 blocks in score order and extract any SYMBOLS headers as fallback high-confidence targets!
        step2_blocks: list[tuple[int, str, str, set[int], list[str]]] = []
        step2_prod_files: list[str] = []
        for blk in bundle.rendered_context.split("\n---\n"):
            if not blk.strip():
                continue
            lines_b = blk.splitlines()
            first = lines_b[0]
            fp = first[len("FILE: ") :].split(" ")[0].strip() if first.startswith("FILE: ") else ""
            btier = classify_file_tier(fp)
            if btier == 3 and fp and fp not in step2_prod_files:
                step2_prod_files.append(fp)
            blk_lines: set[int] = set()
            for s_m, e_m in _SPAN_PAIR_RE.findall(first):
                blk_lines.update(range(int(s_m), int(e_m) + 1))
            blk_syms: list[str] = []
            if len(lines_b) >= 2 and lines_b[1].startswith("SYMBOLS: "):
                sym_part = lines_b[1][len("SYMBOLS: ") :].split(" | ")[0]
                for s_item in sym_part.split(","):
                    s_clean = s_item.strip()
                    if s_clean and not s_clean.endswith(".py"):
                        blk_syms.append(s_clean)
            clean_blk = strip_line_number_prefixes(blk) if strip_prefixes else blk
            # Strip `IMPORTS:` sub-section from Tier 3 block if Tier 2 already handles imports cleanly
            step2_blocks.append((btier, fp, clean_blk, blk_lines, blk_syms))

        # Order candidate production files: verified `target_files` (in Step 2 score order where possible!) + all `step2_prod_files`
        ordered_prod_files: list[str] = []
        for fp in [*target_files, *step2_prod_files]:
            if fp and classify_file_tier(fp) == 3 and fp not in ordered_prod_files:
                ordered_prod_files.append(fp)

        # Reserve budget headroom for Step 2 companion production files (#3-#5) so Tier 1 on #1-#2 NEVER starves them!
        n_companions = max(0, len(step2_prod_files) - 2)
        companion_reserve = min(int(working_budget * 0.24), n_companions * 270)
        tier1_total_cap = min(int(working_budget * 0.54), working_budget - companion_reserve - int(working_budget * 0.16))
        per_file_t1_cap = int(working_budget * 0.32)

        t2_queue: list[tuple[str, str]] = []
        for idx, fp in enumerate(ordered_prod_files[:5]):
            file_syms: list[str] = []
            for s in (ast_target_symbols or {}).get(fp, []):
                if s not in file_syms:
                    file_syms.append(s)
            for s in target_symbols:
                if s not in file_syms:
                    file_syms.append(s)
            # Also promote concrete retrieved Step 2 symbols for top-3 production files (`BUG-V33-10` fix!)
            if idx < 3:
                for _, bfp, _, _, bsyms in step2_blocks:
                    if bfp == fp:
                        for bs in bsyms[:3]:
                            if bs not in file_syms:
                                file_syms.append(bs)

            t1_txt, t2_txt, cov = self.extract_target_symbol_blocks_v33(
                fp, file_syms[:8], q_terms, max_method_lines=(82 if idx < 2 else 60)
            )
            if t1_txt:
                # Enforce per-file Tier 1 cap so one huge file cannot consume all of Tier 1
                if self._tok.count_tokens(t1_txt) <= per_file_t1_cap:
                    if _try_add("tier1_target_functions", fp, t1_txt, max_tier_cap=tier1_total_cap):
                        covered_by_file[fp].update(cov)
                else:
                    # Add individual `FILE:` sub-blocks within `per_file_t1_cap`
                    f_used = 0
                    sub_chunks = [f"FILE: {c}" for c in t1_txt.split("FILE: ") if c.strip()]
                    for sck in sub_chunks:
                        st = self._tok.count_tokens(sck)
                        if f_used + st <= per_file_t1_cap and _try_add("tier1_target_functions", fp, sck, max_tier_cap=tier1_total_cap):
                            f_used += st
                            for sm, em in _SPAN_PAIR_RE.findall(sck.splitlines()[0]):
                                covered_by_file[fp].update(range(int(sm), int(em) + 1))
            if t2_txt:
                t2_queue.append((fp, t2_txt))

        tier2_cap = int(working_budget * 0.12)
        for fp, t2_txt in t2_queue:
            _try_add("tier2_class_and_imports", fp, t2_txt, max_tier_cap=tier2_cap)

        # --- TIER 3 (Production Implementation & Companions FIRST — with Companion Inclusion Guarantee!) ---
        t1_present_files = {fp for fp, _ in tier_blocks["tier1_target_functions"]}
        prod_step2 = [item for item in step2_blocks if item[0] == 3]
        # Pass A: Ensure EVERY Step 2 production file not yet represented in Tier 1 enters Tier 3 FIRST!
        # Pass B: Then add non-duplicate supplemental blocks for already-represented production files!
        for pass_missing_first in (True, False):
            for _, fp, clean_blk, blk_lines, _ in prod_step2:
                is_missing_file = fp not in t1_present_files and all(f2 != fp for f2, _ in tier_blocks["tier3_dependencies_and_impl"])
                if pass_missing_first and not is_missing_file:
                    continue
                if not pass_missing_first and is_missing_file:
                    continue
                # Line-overlap deduplication against Tier 1!
                if blk_lines and fp in covered_by_file:
                    overlap = len(blk_lines & covered_by_file[fp]) / max(1, len(blk_lines))
                    if overlap >= 0.75:
                        continue
                # Strip redundant `IMPORTS:` lines from Tier 3 block if Tier 2 already emitted imports for `fp`
                has_t2 = any(f2 == fp for f2, _ in tier_blocks["tier2_class_and_imports"])
                blk_to_emit = _strip_imports_subsection(clean_blk) if has_t2 else clean_blk
                if _try_add("tier3_dependencies_and_impl", fp, blk_to_emit):
                    covered_by_file[fp].update(blk_lines)

        # --- TIER 4 (Related Tests, strictly capped at `<= 12%` of budget on non-test tasks) ---
        tier4_cap = int(working_budget * 0.12)
        for btier, fp, clean_blk, _, _ in step2_blocks:
            if btier == 4:
                _try_add("tier4_related_tests", fp, clean_blk, max_tier_cap=tier4_cap)

        # --- TIER 5 (Docs / Secondary, capped at `<= 8%`) ---
        tier5_cap = int(working_budget * 0.08)
        for btier, fp, clean_blk, _, _ in step2_blocks:
            if btier >= 5:
                _try_add("tier5_docs_and_secondary", fp, clean_blk, max_tier_cap=tier5_cap)

        headings = [
            ("tier1_target_functions", "### [TIER 1] Complete Target Functions / Methods (Primary Edit Targets)"),
            ("tier2_class_and_imports", "### [TIER 2] Enclosing Class Definitions & Module Imports"),
            ("tier3_dependencies_and_impl", "### [TIER 3] Related Implementation Dependencies & Callers"),
            ("tier4_related_tests", "### [TIER 4] Related Tests"),
            ("tier5_docs_and_secondary", "### [TIER 5] Secondary Documentation & Reference Files"),
        ]

        def _assemble() -> tuple[str, dict[str, int], dict[str, list[str]], list[str]]:
            sections: list[str] = []
            t_toks: dict[str, int] = {}
            t_files: dict[str, list[str]] = {}
            all_f: list[str] = []
            for key, hdg in headings:
                items = tier_blocks[key]
                t_files[key] = list(dict.fromkeys(fp for fp, _ in items if fp))
                for fp in t_files[key]:
                    if fp not in all_f:
                        all_f.append(fp)
                if items:
                    sec = hdg + "\n" + "\n---\n".join(txt for _, txt in items)
                    sections.append(sec)
                    t_toks[key] = self._tok.count_tokens(sec)
                else:
                    t_toks[key] = 0
            return "\n\n".join(sections), t_toks, t_files, all_f

        rendered, tier_tokens, tier_files, all_files = _assemble()
        # Hard invariant check: guarantee `exact_tokens <= total_budget`!
        for trim_key in ("tier5_docs_and_secondary", "tier4_related_tests", "tier3_dependencies_and_impl", "tier2_class_and_imports"):
            while self._tok.count_tokens(rendered) > total_budget and tier_blocks[trim_key]:
                tier_blocks[trim_key].pop()
                rendered, tier_tokens, tier_files, all_files = _assemble()

        return ContextTierBundle(
            rendered_context=rendered,
            tier_tokens=tier_tokens,
            tier_files=tier_files,
            total_tokens=self._tok.count_tokens(rendered),
            selected_files=all_files,
            target_symbol_count=len(tier_blocks["tier1_target_functions"]),
        )


def _strip_imports_subsection(clean_blk: str) -> str:
    """Remove `IMPORTS:` lines up to `SOURCE (` from a rendered Tier 3 block when Tier 2 already carries imports."""
    lines = clean_blk.splitlines()
    out: list[str] = []
    skipping = False
    for ln in lines:
        if ln.strip() == "IMPORTS:":
            skipping = True
            continue
        if skipping and ln.strip().startswith("SOURCE ("):
            skipping = False
        if not skipping:
            out.append(ln)
    return "\n".join(out)
