"""Isolated GraphLox v3.3 Retrieval Refiner (`retrieval_v33.py`).

Improves retrieval quality over `v3.1` and `v3.2` WITHOUT modifying any frozen `v2.9`, `v3.1`,
or `v3.2` file:
  1. Non-production, `.pyi` stub, and C/C++ header attenuation (when issue is a Python task)
     BEFORE production `lex_norm` normalization so non-Python/gallery files never crush Python
     seed scores below the `0.35` graph expansion threshold.
  2. Two-tier candidate diversity + intra-file concrete symbol retention: prevents high-chunk
     files from drowning distinct files in `_rank()` while retaining up to 6 concrete callable
     hits per selected file so context packing never gets trapped on a class docstring or outer chunk.
  3. Deprecated wrapper attenuation & target promotion: detects `@deprecated` / `@_api.deprecated`
     compatibility wrappers via AST; when the deprecated symbol name is not explicitly mentioned in
     the issue, down-weights the wrapper and promotes its active in-file delegation target.
  4. Real AST `__init__.py` package re-export & cross-file AST companion discovery via
     `PackageReexportResolver` (replaces `v3.2`'s noisy unverified lexical `co_query`, preserving
     full file/line provenance for every inferred relationship).
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Any

from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v27.lexical_index import LexicalHit, extract_query_terms_and_literals
from graphlox.product.v29_debug.engine import V29DebugEngine, _EXPLICIT_NON_PROD_TRIGGERS
from graphlox.product.v33_engineering_campaign.reexport_resolver import (
    InferredRelationshipProvenance,
    PackageReexportResolver,
    RelationshipKind,
    is_deprecated_ast_callable,
)

_URL_RE = re.compile(r"https?://\S+|github\.com/\S+|images\.githubusercontent\.com/\S+", re.IGNORECASE)
_LAST_MOD_RE = re.compile(r"\(last modified by [^)]+\)", re.IGNORECASE)

_NON_PROD_PATH_SEGMENTS = (
    "/galleries/",
    "/gallery/",
    "/tools/",
    "/plot_types/",
    "/extern/",
    "/bench/",
    "/benchmarks/",
    "/asv_bench/",
    "/examples/",
    "/example/",
    "/tutorials/",
    "/tutorial/",
    "/testing/example_scripts/",
    "/doc/",
    "/docs/",
)

_C_EXT_SUFFIXES = (".h", ".hpp", ".c", ".cpp", ".cxx", ".cc")


def classify_non_prod_path_v33(file_path: str) -> tuple[bool, bool, bool]:
    """Return `(is_non_prod_support, is_type_stub, is_c_header_or_ext)`."""
    low = file_path.replace("\\", "/").lower()
    padded = f"/{low}/"
    is_np = any(seg in padded for seg in _NON_PROD_PATH_SEGMENTS)
    is_stub = low.endswith(".pyi")
    is_c_ext = low.endswith(_C_EXT_SUFFIXES)
    return is_np, is_stub, is_c_ext


def clean_and_boost_issue_query_v33(issue_description: str) -> str:
    """Strip URLs and issue-tracker metadata noise and gently emphasize the concise title line."""
    cleaned = _URL_RE.sub(" ", issue_description)
    cleaned = _LAST_MOD_RE.sub(" ", cleaned)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    title = lines[0][:160] if lines else ""
    if title:
        return f"{title}\n{title}\n{cleaned}"
    return cleaned


def extract_distinctive_title_terms(task_description: str) -> set[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "when", "does", "doesn",
        "not", "into", "properly", "using", "issue", "bug", "error", "fix", "work",
        "should", "have", "has", "are", "was", "were", "can", "will", "use", "used",
        "add", "make", "allow", "support", "value", "values",
    }
    cleaned = _URL_RE.sub(" ", task_description)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    title = lines[0][:180] if lines else ""
    out: set[str] = set()
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", title):
        low = tok.lower()
        if low not in stop:
            out.add(low)
    return out


@dataclass(frozen=True, slots=True)
class V33RetrievalConfig:
    wide_lexical_top_k: int = 220
    max_rank_units_per_file: int = 2
    max_intra_symbols_per_file: int = 6
    capped_pool_size: int = 96
    non_prod_factor: float = 0.25
    type_stub_factor: float = 0.35
    c_ext_factor_on_python_task: float = 0.45
    deprecated_wrapper_factor: float = 0.52
    reexport_provenance_boost: float = 0.24
    companion_provenance_boost: float = 0.16
    enable_query_cleaning: bool = True
    enable_prod_renorm: bool = True
    enable_deprecated_attenuation: bool = True
    enable_ast_reexport_resolution: bool = True
    enable_ast_companion_resolution: bool = True


class V33RetrievalRefiner:
    """Evidence-driven v3.3 retrieval refiner with AST provenance and intra-file symbol retention."""

    def __init__(self, engine: V29DebugEngine, config: V33RetrievalConfig | None = None) -> None:
        self._eng = engine
        self._cfg = config or V33RetrievalConfig()

    def _apply_deprecated_ast_adjustment(
        self,
        hits: list[tuple[float, LexicalHit]],
        resolver: PackageReexportResolver,
        raw_issue_low: str,
    ) -> tuple[list[tuple[float, LexicalHit]], list[InferredRelationshipProvenance]]:
        """Down-weight unmentioned `@deprecated` wrapper functions and record active delegation targets."""
        if not self._cfg.enable_deprecated_attenuation:
            return hits, []

        # Inspect ONLY top-12 distinct Python files AND ONLY callables actually matched by `hits`!
        hits_by_py_file: dict[str, list[LexicalHit]] = defaultdict(list)
        top_py_files: list[str] = []
        for _, h in hits:
            if h.file_path.endswith(".py") and not h.is_test:
                if h.file_path not in top_py_files:
                    if len(top_py_files) >= 12:
                        continue
                    top_py_files.append(h.file_path)
                if len(hits_by_py_file[h.file_path]) < 6:
                    hits_by_py_file[h.file_path].append(h)

        deprecated_spans_by_file: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
        promoted_targets_by_file: dict[str, set[str]] = defaultdict(set)
        provenances: list[InferredRelationshipProvenance] = []

        for fp in top_py_files:
            file_hits = hits_by_py_file[fp]
            parsed = resolver.parse_file(fp)
            if parsed is None:
                continue
            _, tree = parsed
            callables_by_short: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    callables_by_short[node.name].append((node.name, node.lineno, getattr(node, "end_lineno", node.lineno)))
                elif isinstance(node, ast.ClassDef):
                    for sub in node.body:
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            callables_by_short[sub.name].append((f"{node.name}.{sub.name}", sub.lineno, getattr(sub, "end_lineno", sub.lineno)))

            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                ns, ne = node.lineno, getattr(node, "end_lineno", node.lineno)
                # CRITICAL: Only adjust if one of the file's top lexical hits actually landed on this callable!
                matched_this_fn = any(
                    h.qualified_name.endswith(f".{node.name}")
                    or (h.start_line is not None and (ns - 3) <= h.start_line <= ne)
                    for h in file_hits[:3]
                )
                if not matched_this_fn:
                    continue
                is_dep, targets = is_deprecated_ast_callable(node)
                if not is_dep:
                    continue
                if node.name.lower() in raw_issue_low:
                    continue
                deprecated_spans_by_file[fp].append((ns, ne, node.name))
                for t_short in targets:
                    for q_tgt, ts, _ in callables_by_short.get(t_short, []):
                        if q_tgt != node.name:
                            promoted_targets_by_file[fp].add(t_short)
                            provenances.append(
                                InferredRelationshipProvenance(
                                    source_file=fp,
                                    source_symbol=node.name,
                                    source_line=ns,
                                    target_file=fp,
                                    target_symbol=q_tgt,
                                    target_line=ts,
                                    relationship_kind=RelationshipKind.DEPRECATED_WRAPPER_TARGET,
                                    confidence=0.95,
                                )
                            )

        if not deprecated_spans_by_file:
            return hits, provenances

        # Compute max non-deprecated score per affected file so active delegation targets inherit proper rank
        best_file_score: dict[str, float] = defaultdict(float)
        for sc, h in hits:
            if h.file_path in promoted_targets_by_file:
                best_file_score[h.file_path] = max(best_file_score[h.file_path], sc)

        adjusted_out: list[tuple[float, LexicalHit]] = []
        for sc, h in hits:
            fp = h.file_path
            new_sc = sc
            if fp in deprecated_spans_by_file and h.start_line is not None:
                for ds, de, dname in deprecated_spans_by_file[fp]:
                    if (ds - 3) <= h.start_line <= de or h.qualified_name.endswith(f".{dname}"):
                        new_sc = sc * self._cfg.deprecated_wrapper_factor
                        break
            if fp in promoted_targets_by_file:
                short_q = h.qualified_name.split(".")[-1]
                if short_q in promoted_targets_by_file[fp] and new_sc == sc:
                    # Lift active implementation to at least 96% of the wrapper's raw lexical match in the same file
                    new_sc = max(sc, best_file_score[fp] * 0.96)
            adjusted_out.append((new_sc, h))
        return adjusted_out, provenances

    def retrieve_ranked_candidates(
        self,
        task_description: str,
        *,
        token_budget: int = 2600,
    ) -> dict[str, Any]:
        """Run complete v3.3 retrieval pipeline returning ranked candidates, intra-file symbol hits,
        and full AST relationship provenance (prior to Step 2 context packing)."""
        if not self._eng.store.exists() or not self._eng.lexical_store.exists():
            self._eng.index(force_full=not self._eng.store.exists())

        query_text = (
            clean_and_boost_issue_query_v33(task_description)
            if self._cfg.enable_query_cleaning
            else task_description
        )
        desc_low = task_description.lower()
        explicit_non_prod = any(k in desc_low for k in _EXPLICIT_NON_PROD_TRIGGERS) or any(
            k in desc_low for k in ("galleries/", "tools/boilerplate", ".pyi", "benchmark")
        )
        explicit_c_ext = any(ext in desc_low for ext in (".cpp", ".cxx", ".h ", ".hpp", "c++", "cython", ".pyx"))

        spec = self._eng._task_engine.understand(query_text)
        extra_terms = set(spec.entities) | set(spec.symbol_candidates)

        raw_hits = self._eng.lexical_store.search_bm25f(
            query_text,
            top_k=self._cfg.wide_lexical_top_k,
            enable_literals=self._eng._config.enable_literals,
            extra_query_terms=extra_terms,
        )

        file_hashes, _ = self._eng._get_file_hashes_cached()
        resolver = PackageReexportResolver(self._eng._root, known_files=set(file_hashes.keys()))

        # Step 1: Non-prod, stub, and C-header attenuation
        prelim: list[tuple[float, LexicalHit]] = []
        for h in raw_hits:
            is_np, is_stub, is_c = classify_non_prod_path_v33(h.file_path)
            fac = 1.0
            if not explicit_non_prod:
                if is_np:
                    fac *= self._cfg.non_prod_factor
                if is_stub:
                    fac *= self._cfg.type_stub_factor
            if is_c and not explicit_c_ext:
                fac *= self._cfg.c_ext_factor_on_python_task
            prelim.append((h.bm25f_score * fac, h))

        # Step 2: AST deprecated-wrapper attenuation & active-target promotion
        prelim, dep_provs = self._apply_deprecated_ast_adjustment(prelim, resolver, desc_low)

        max_prod_bm25 = 0.0
        for sc, h in prelim:
            is_np, is_stub, is_c = classify_non_prod_path_v33(h.file_path)
            if not is_np and not is_stub and not is_c and not h.is_test:
                if sc > max_prod_bm25:
                    max_prod_bm25 = sc
        denom = max_prod_bm25 if (self._cfg.enable_prod_renorm and max_prod_bm25 > 0.0) else (
            max((sc for sc, _ in prelim), default=1.0) or 1.0
        )
        prelim.sort(key=lambda x: -x[0])

        # Step 3: Two-tier retention — (a) per-file concrete callable map for deep span drill-down,
        # and (b) file-diverse pool (`max_rank_units_per_file`) for `_rank()`
        intra_file_hits: dict[str, list[LexicalHit]] = defaultdict(list)
        for sc, h in prelim:
            norm_h = replace(h, bm25f_score=sc, lex_norm=min(1.0, sc / denom))
            cur_list = intra_file_hits[h.file_path]
            if len(cur_list) < self._cfg.max_intra_symbols_per_file:
                # Prefer concrete callable/class declarations over generic `file` gap chunks
                if h.node_kind != "file" or not cur_list:
                    if all(abs((x.start_line or 0) - (h.start_line or 0)) > 8 or x.qualified_name != h.qualified_name for x in cur_list):
                        cur_list.append(norm_h)

        per_file_cnt: dict[str, int] = defaultdict(int)
        balanced_hits: list[LexicalHit] = []
        # Strictly preserve raw score order across all unit kinds (`file`, `class`, `method`, `function`)
        # so high-scoring `file` units (e.g. `contour.py`, `_tricontour.py`) are NEVER displaced!
        for sc, h in prelim:
            if len(balanced_hits) >= self._cfg.capped_pool_size:
                break
            if per_file_cnt[h.file_path] >= self._cfg.max_rank_units_per_file:
                continue
            per_file_cnt[h.file_path] += 1
            balanced_hits.append(replace(h, bm25f_score=sc, lex_norm=min(1.0, sc / denom)))

        all_provenances: list[InferredRelationshipProvenance] = list(dep_provs)
        reexport_bonus_by_file: dict[str, float] = defaultdict(float)
        ast_target_symbols_by_file: dict[str, list[str]] = defaultdict(list)

        for p in dep_provs:
            if p.target_symbol not in ast_target_symbols_by_file[p.target_file]:
                ast_target_symbols_by_file[p.target_file].append(p.target_symbol)

        # Step 4: Real AST `__init__.py` Package Re-Export Resolution (ZERO invented edges!)
        # Trace ONLY the actual matched top-level class/function symbols of top-3 seed production hits!
        if self._cfg.enable_ast_reexport_resolution and prelim:
            title_terms = extract_distinctive_title_terms(task_description)
            seed_syms_by_file: dict[str, list[str]] = defaultdict(list)
            seed_prod_files: list[str] = []
            for _, h in prelim:
                is_np, is_stub, is_c = classify_non_prod_path_v33(h.file_path)
                if not is_np and not is_stub and not is_c and not h.is_test and h.file_path.endswith(".py"):
                    if h.file_path not in seed_prod_files:
                        if len(seed_prod_files) >= 3:
                            continue
                        seed_prod_files.append(h.file_path)
                    # Extract the top-level symbol name inside `h.file_path` from `h.qualified_name`
                    mod_parts = h.file_path[:-3].replace("/", ".").split(".")
                    q_parts = h.qualified_name.split(".")
                    # Skip module prefix tokens to get the top-level class/function name!
                    idx_q = 0
                    while idx_q < len(q_parts) and idx_q < len(mod_parts) and q_parts[idx_q] == mod_parts[idx_q]:
                        idx_q += 1
                    if idx_q < len(q_parts):
                        top_sym = q_parts[idx_q]
                        if top_sym not in seed_syms_by_file[h.file_path]:
                            seed_syms_by_file[h.file_path].append(top_sym)

            reexports = []
            for sfp in seed_prod_files:
                matched_s = seed_syms_by_file.get(sfp, [])
                if matched_s:
                    reexports.extend(resolver.resolve_package_reexports(sfp, symbol_names=matched_s[:3]))

            if reexports:
                top2_terms: set[str] = set()
                for sfp in seed_prod_files[:2]:
                    for tok in sfp.replace("/", " ").replace(".py", "").split():
                        top2_terms.add(tok.lower())
                    for sname in seed_syms_by_file.get(sfp, []):
                        top2_terms.add(sname.lower())

                existing_nids = {h.node_id for h in balanced_hits}
                checked_consumer_files: dict[str, list[InferredRelationshipProvenance]] = {}
                # Bound AST inspection to at most 35 distinct candidate files from `prelim` for fast execution
                for sc, h in prelim:
                    fp = h.file_path
                    if fp in seed_prod_files[:2] or h.is_test or not fp.endswith(".py"):
                        continue
                    is_np, is_stub, is_c = classify_non_prod_path_v33(fp)
                    if is_np or is_stub or is_c:
                        continue
                    norm_val = min(1.0, sc / denom)
                    if norm_val < 0.30:
                        continue
                    mterms = {t.lower() for t in h.matched_terms}
                    novel_title_hits = (mterms & title_terms) - top2_terms
                    # Only inspect consumer files that ALSO cover at least 1 novel issue-title concept!
                    if not novel_title_hits:
                        continue
                    if fp not in checked_consumer_files:
                        if len(checked_consumer_files) >= 35:
                            continue
                        checked_consumer_files[fp] = resolver.check_file_reexport_consumption(fp, reexports)
                    provs = checked_consumer_files[fp]
                    if not provs:
                        continue

                    boost = self._cfg.reexport_provenance_boost * norm_val + (
                        0.20 if len(novel_title_hits) >= 2 else 0.08
                    )
                    if boost > reexport_bonus_by_file[fp]:
                        reexport_bonus_by_file[fp] = boost
                    for pv in provs:
                        if pv not in all_provenances:
                            all_provenances.append(pv)
                        if pv.source_symbol and pv.source_symbol != fp and pv.source_symbol not in ast_target_symbols_by_file[fp]:
                            ast_target_symbols_by_file[fp].append(pv.source_symbol)
                    if h.node_id not in existing_nids:
                        balanced_hits.append(replace(h, bm25f_score=sc, lex_norm=norm_val))
                        existing_nids.add(h.node_id)

        # Step 5: Execute frozen `V29DebugEngine._rank()` untouched
        ranked, ambig_edges = self._eng._rank(
            lexical_hits=tuple(balanced_hits),
            task_spec=spec,
            token_budget=token_budget,
            cfg=self._eng._config,
        )

        # Step 6: Post-rank non-prod guard + AST re-export bonus + Cross-File AST Companion Discovery
        temp_ranked: list[HybridCandidate] = []
        for c in ranked:
            is_np, is_stub, is_c = classify_non_prod_path_v33(c.file_path)
            fac = 1.0
            if not explicit_non_prod:
                if is_np:
                    fac *= self._cfg.non_prod_factor
                if is_stub:
                    fac *= self._cfg.type_stub_factor
            if is_c and not explicit_c_ext:
                fac *= self._cfg.c_ext_factor_on_python_task
            bonus = reexport_bonus_by_file.get(c.file_path, 0.0) if (fac == 1.0 and not c.is_test) else 0.0
            new_sc = c.final_score * fac + bonus
            reason = c.reason
            if bonus > 0.0:
                reason = f"{reason} + AST_REEXPORT(+{bonus:.2f})"
            temp_ranked.append(replace(c, final_score=new_sc, reason=reason) if (fac < 1.0 or bonus > 0.0) else c)

        temp_ranked.sort(key=lambda c: (-c.final_score, -c.lex_score, -c.graph_score, c.file_path, c.start_line or 0))

        # Step 7: Trace direct AST cross-file companion calls/inheritance from top-4 production anchors!
        companion_bonus_by_file: dict[str, float] = defaultdict(float)
        if self._cfg.enable_ast_companion_resolution and temp_ranked:
            anchor_prod: list[str] = []
            for c in temp_ranked:
                is_np, is_stub, is_c = classify_non_prod_path_v33(c.file_path)
                if not c.is_test and not is_np and not is_stub and not is_c and c.file_path.endswith(".py"):
                    if c.file_path not in anchor_prod:
                        anchor_prod.append(c.file_path)
                    if len(anchor_prod) >= 4:
                        break

            ranked_file_set = {c.file_path for c in temp_ranked}
            for afp in anchor_prod:
                a_spans: list[tuple[int, int]] = []
                for h in intra_file_hits.get(afp, [])[:3]:
                    if h.start_line and h.end_line:
                        a_spans.append((h.start_line, h.end_line))
                comp_provs = resolver.resolve_cross_file_ast_companions(afp, a_spans)
                for cp in comp_provs:
                    all_provenances.append(cp)
                    if cp.target_symbol not in ast_target_symbols_by_file[cp.target_file]:
                        ast_target_symbols_by_file[cp.target_file].append(cp.target_symbol)
                    # Only boost companion files that ALSO appeared in the candidate pool (or top-2 anchor direct call)
                    if cp.target_file in ranked_file_set and cp.target_file not in anchor_prod[:2]:
                        companion_bonus_by_file[cp.target_file] = max(
                            companion_bonus_by_file[cp.target_file],
                            self._cfg.companion_provenance_boost * cp.confidence,
                        )

        if companion_bonus_by_file:
            final_ranked: list[HybridCandidate] = []
            for c in temp_ranked:
                cb = companion_bonus_by_file.get(c.file_path, 0.0) if not c.is_test else 0.0
                if cb > 0.0:
                    final_ranked.append(
                        replace(c, final_score=c.final_score + cb, reason=f"{c.reason} + AST_COMPANION(+{cb:.2f})")
                    )
                else:
                    final_ranked.append(c)
            final_ranked.sort(key=lambda c: (-c.final_score, -c.lex_score, -c.graph_score, c.file_path, c.start_line or 0))
            temp_ranked = final_ranked

        q_weights, _ = extract_query_terms_and_literals(query_text)
        query_terms = set(q_weights.keys()) | {t.lower() for t in extra_terms}
        ranked_files: list[str] = []
        for c in temp_ranked:
            if c.file_path not in ranked_files:
                ranked_files.append(c.file_path)

        return {
            "ranked_candidates": tuple(temp_ranked),
            "ranked_files": ranked_files,
            "intra_file_hits": dict(intra_file_hits),
            "ast_target_symbols": {k: list(v) for k, v in ast_target_symbols_by_file.items()},
            "provenances": [p.to_dict() for p in all_provenances],
            "provenance_objects": tuple(all_provenances),
            "query_terms": query_terms,
            "file_hashes": file_hashes,
            "ambiguous_edges_count": len(ambig_edges),
            "explicit_test_task": (spec.intent.value == "add_tests") or ("add test" in desc_low),
        }
