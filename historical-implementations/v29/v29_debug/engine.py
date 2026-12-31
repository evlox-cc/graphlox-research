"""Isolated `v29-source-debug-candidate-01` Engine (`2.9.0-debug-rc1`).

Combines:
- SD-01: `BalancedCodingContextPacker` (restores 4K multi-file recall while keeping AST drill-down)
- RC-CODE-01A: Strict non-prod support path trigger (never tripped by `"for example"` prose)
- SD-03: True delta SQLite graph (`DeltaRepoGraphStore.save_delta()`) + delta lexical (`IncrementalLexicalStore`)
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.graph_model import EdgeKind, EvidenceType, NodeKind, RepoGraph
from graphlox.product.repo_intel import CONTEXT_CONTRACT_VERSION
from graphlox.product.sync import IncrementalSyncEngine, SyncResult
from graphlox.product.task_understanding import TaskIntent, TaskSpec, TaskUnderstandingEngine
from graphlox.product.v27.hybrid_ranking import (
    EDGE_KIND_WEIGHTS,
    EVIDENCE_WEIGHTS,
    MAX_GRAPH_SCORE,
    W_LITERAL_BONUS,
    GraphEdgeSignal,
    HybridCandidate,
    _file_node_ids_sqlite,
    _query_graph_neighbors_memory,
    _query_graph_neighbors_sqlite,
)
from graphlox.product.v27.lexical_index import LexicalHit, extract_query_terms_and_literals
from graphlox.product.v28_coding_reliability.incremental_lexical import IncrementalLexicalStore
from graphlox.product.v29_debug.context_builder import BalancedCodingContextPacker
from graphlox.product.v29_debug.delta_graph_store import DeltaRepoGraphStore

V29_DEBUG_VERSION = "2.9.0-debug-rc1"

_VENDOR_SEGMENTS = (
    "/vendor/", "/vendored/", "/_vendor/", "/third_party/",
    "/packages/urllib3/", "/packages/chardet/",
)
_NON_PROD_SUPPORT_SEGMENTS = (
    "/doc/", "/docs/", "/examples/", "/example/", "/tutorials/", "/tutorial/",
    "/bench/", "/benchmarks/", "/asv_bench/", "/scripts/", "/testing/example_scripts/",
)
_EXPLICIT_NON_PROD_TRIGGERS = (
    "doc/", "docs/", "examples/", "tutorials/", "asv_bench/",
    "sphinx conf.py", "update docs", "fix tutorial", "documentation build",
)


def _is_vendored_path(file_path: str) -> bool:
    padded = f"/{file_path.replace(chr(92), '/').lower()}/"
    return any(seg in padded for seg in _VENDOR_SEGMENTS)


def _is_non_prod_support_path(file_path: str) -> bool:
    padded = f"/{file_path.replace(chr(92), '/').lower()}/"
    return any(seg in padded for seg in _NON_PROD_SUPPORT_SEGMENTS)


def _adaptive_weights_for_budget(token_budget: int, *, enable_adaptive: bool = True) -> tuple[float, float]:
    if not enable_adaptive:
        return 0.72, 0.28
    if token_budget <= 1000:
        return 0.88, 0.12
    if token_budget <= 2000:
        return 0.84, 0.16
    return 0.72, 0.28


@dataclass(frozen=True, slots=True)
class V29DebugConfig:
    enable_graph_expansion: bool = True
    enable_literals: bool = True
    enable_evidence_weighting: bool = True
    enable_hub_damping: bool = True
    enable_diversity_packing: bool = True
    enable_budget_adaptive_graph: bool = True
    enable_vendor_attenuation: bool = True
    enable_non_prod_attenuation: bool = True
    enable_ast_drilldown: bool = True
    surrounding_lines: int = 6
    lexical_top_k: int = 80
    max_seeds_to_expand: int = 8


class V29DebugEngine:
    """Isolated `v29-source-debug-candidate-01` engine with delta graph + lexical SQLite sync."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir: Path | str | None = None,
        config: V29DebugConfig | None = None,
        reuse_shared_lexical_if_present: bool = False,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._config = config or V29DebugConfig()
        self._delta_store = DeltaRepoGraphStore(self._root, state_dir=state_dir, backend="sqlite")
        self._sync_engine = IncrementalSyncEngine(self._root, store=self._delta_store)
        db_name = "hybrid_lexical_v29.sqlite"
        if reuse_shared_lexical_if_present and not (self._delta_store.state_dir / db_name).is_file():
            if (self._delta_store.state_dir / "hybrid_lexical.sqlite").is_file():
                db_name = "hybrid_lexical.sqlite"
        self._lexical_store = IncrementalLexicalStore(self._delta_store.state_dir, db_name=db_name)
        self._task_engine = TaskUnderstandingEngine()
        self._tokenizer = TiktokenTokenizer()
        self._packer = BalancedCodingContextPacker(self._root, tokenizer=self._tokenizer)
        self._lock = threading.RLock()
        self._graph: RepoGraph | None = None
        self._fh_cache_mtime: float | None = None
        self._fh_cache: dict[str, str] = {}
        self._built_at_cache: str = ""
        self._last_sync_telemetry: dict[str, Any] = {}

    @property
    def store(self) -> DeltaRepoGraphStore:
        return self._delta_store

    @property
    def lexical_store(self) -> IncrementalLexicalStore:
        return self._lexical_store

    @property
    def last_sync_telemetry(self) -> dict[str, Any]:
        return self._last_sync_telemetry

    def index(self, *, force_full: bool = False) -> SyncResult:
        """Index or incrementally sync using O(changed_rows) delta SQLite for BOTH graph and lexical stores."""
        with self._lock:
            t0 = time.perf_counter()
            prev_graph = self._graph
            # Run IncrementalSyncEngine WITHOUT full SQLite rewrite (`persist=False`),
            # then persist via `DeltaRepoGraphStore.save_delta()` under exclusive lock!
            t_sync0 = time.perf_counter()
            res = self._sync_engine.sync(force_full=force_full, persist=False)
            sync_compute_ms = (time.perf_counter() - t_sync0) * 1000.0

            t_g0 = time.perf_counter()
            changed = bool(res.added_files or res.modified_files or res.deleted_files or res.renamed_files or force_full or not self._delta_store.exists())
            if changed:
                with self._delta_store.exclusive_lock():
                    persisted = str(
                        self._delta_store.save_delta(
                            None if force_full else prev_graph,
                            res.graph,
                        )
                    )
            else:
                persisted = str(self._delta_store.graph_path)
                self._delta_store._last_persist_telemetry = {"mode": "noop"}
            graph_persist_ms = (time.perf_counter() - t_g0) * 1000.0

            t_l0 = time.perf_counter()
            lex_res = self._lexical_store.sync_from_graph(
                res.graph, self._root, force_full=force_full
            )
            lex_persist_ms = (time.perf_counter() - t_l0) * 1000.0

            self._graph = res.graph
            self._fh_cache_mtime = None
            total_ms = (time.perf_counter() - t0) * 1000.0
            self._last_sync_telemetry = {
                "total_ms": round(total_ms, 2),
                "sync_compute_ms": round(sync_compute_ms, 2),
                "graph_persist_ms": round(graph_persist_ms, 2),
                "lexical_persist_ms": round(lex_persist_ms, 2),
                "graph_persist": dict(self._delta_store.last_persist_telemetry),
                "lexical_persist": dict(lex_res),
            }
            return SyncResult(
                graph=res.graph,
                full_rebuild=res.full_rebuild,
                added_files=res.added_files,
                modified_files=res.modified_files,
                deleted_files=res.deleted_files,
                renamed_files=res.renamed_files,
                widened_dependents=res.widened_dependents,
                files_reparsed=res.files_reparsed,
                files_reused_from_cache=res.files_reused_from_cache,
                integrity_errors=res.integrity_errors,
                elapsed_ms=total_ms,
                persisted_path=persisted,
            )

    def sync(self) -> SyncResult:
        return self.index(force_full=False)

    def _get_file_hashes_cached(self) -> tuple[dict[str, str], str]:
        if self._graph is not None:
            return self._graph.file_hashes, self._graph.built_at_utc
        sp = self._delta_store.sqlite_path
        mtime = sp.stat().st_mtime if sp.is_file() else -1.0
        if self._fh_cache_mtime != mtime or not self._fh_cache:
            self._fh_cache = self._delta_store.get_file_hashes_lazy()
            self._built_at_cache = self._delta_store.get_meta_value_lazy("built_at_utc", "")
            self._fh_cache_mtime = mtime
        return self._fh_cache, self._built_at_cache

    def _rank(
        self,
        *,
        lexical_hits: tuple[LexicalHit, ...],
        task_spec: TaskSpec,
        token_budget: int,
        cfg: V29DebugConfig,
    ) -> tuple[tuple[HybridCandidate, ...], list[dict[str, Any]]]:
        if not lexical_hits:
            return (), []

        w_lex, w_graph = _adaptive_weights_for_budget(
            token_budget, enable_adaptive=cfg.enable_budget_adaptive_graph
        )
        lex_by_node: dict[str, LexicalHit] = {}
        for h in lexical_hits:
            prev = lex_by_node.get(h.node_id)
            if prev is None or h.lex_norm > prev.lex_norm:
                lex_by_node[h.node_id] = h

        seed_lex_score: dict[str, float] = {}
        seed_qname: dict[str, str] = {}
        seed_file_by_id: dict[str, str] = {}
        seed_file_paths: list[str] = []

        for h in lexical_hits:
            if len(seed_lex_score) < cfg.max_seeds_to_expand and h.lex_norm >= 0.35:
                if h.node_id not in seed_lex_score:
                    seed_lex_score[h.node_id] = h.lex_norm
                    seed_qname[h.node_id] = h.qualified_name
                    seed_file_by_id[h.node_id] = h.file_path
                if h.file_path not in seed_file_paths and len(seed_file_paths) < 5:
                    seed_file_paths.append(h.file_path)

        if cfg.enable_graph_expansion and seed_file_paths:
            if self._graph is not None:
                for fp in seed_file_paths:
                    for fn in self._graph.nodes_in_file(fp):
                        if fn.kind == NodeKind.FILE and fn.node_id not in seed_lex_score:
                            best_fp = max(h.lex_norm for h in lexical_hits if h.file_path == fp)
                            seed_lex_score[fn.node_id] = best_fp * 0.85
                            seed_qname[fn.node_id] = fp
                            seed_file_by_id[fn.node_id] = fp
            else:
                fmap = _file_node_ids_sqlite(self._delta_store, seed_file_paths)
                for fp, fnid in fmap.items():
                    if fnid not in seed_lex_score:
                        best_fp = max(h.lex_norm for h in lexical_hits if h.file_path == fp)
                        seed_lex_score[fnid] = best_fp * 0.85
                        seed_qname[fnid] = fp
                        seed_file_by_id[fnid] = fp

        graph_scores_by_node: dict[str, float] = defaultdict(float)
        graph_scores_by_file: dict[str, float] = defaultdict(float)
        signals_by_node: dict[str, list[GraphEdgeSignal]] = defaultdict(list)
        signals_by_file: dict[str, list[GraphEdgeSignal]] = defaultdict(list)
        expanded_node_info: dict[str, tuple[Any, ...]] = {}
        linked_test_files: set[str] = set()
        ambig_diag: list[dict[str, Any]] = []

        if cfg.enable_graph_expansion and seed_lex_score:
            allowed_kinds = set(EDGE_KIND_WEIGHTS.keys())
            seed_ids = list(seed_lex_score.keys())
            if self._graph is not None:
                edge_rows, deg_map = _query_graph_neighbors_memory(self._graph, seed_ids, allowed_kinds)
            else:
                edge_rows, deg_map = _query_graph_neighbors_sqlite(self._delta_store, seed_ids, allowed_kinds)

            for r in edge_rows:
                src_id, tgt_id, direction, ekind, ev_type, conf, s_file, line_no = r[:8]
                nb_id, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_meta = r[8:16]
                seed_id = src_id if direction == "outgoing" else tgt_id
                seed_fp = seed_file_by_id.get(seed_id, "")
                if nb_id == seed_id or (seed_fp and nb_fp == seed_fp):
                    continue
                s_lex = seed_lex_score.get(seed_id, 0.0)
                if s_lex <= 0.0:
                    continue

                if ev_type in (EvidenceType.AMBIGUOUS.value, EvidenceType.UNRESOLVED.value):
                    ambig_diag.append({
                        "source_id": src_id, "target_id": tgt_id,
                        "edge_kind": ekind, "evidence_type": ev_type,
                        "source_file": s_file, "line_no": line_no,
                    })

                ev_w = EVIDENCE_WEIGHTS.get(ev_type, 0.5) if cfg.enable_evidence_weighting else 1.0
                if ev_w <= 0.0:
                    continue
                kind_w = EDGE_KIND_WEIGHTS.get(ekind, 0.6)
                if ekind == EdgeKind.TESTS.value and task_spec.intent not in (TaskIntent.ADD_TESTS, TaskIntent.BUG_FIX):
                    kind_w = 0.45
                deg = deg_map.get(nb_id, 1)
                hub_damp = (1.0 / math.log2(2.0 + max(1, deg))) if cfg.enable_hub_damping else 1.0
                conf_w = float(conf) if cfg.enable_evidence_weighting else 1.0
                contrib = s_lex * ev_w * kind_w * conf_w * hub_damp

                sig = GraphEdgeSignal(
                    source_id=src_id, target_id=tgt_id, direction=direction,
                    edge_kind=ekind, evidence_type=ev_type, confidence=float(conf),
                    source_file=s_file, line_no=line_no,
                    seed_qname=seed_qname.get(seed_id, seed_id), contribution=contrib,
                )
                graph_scores_by_node[nb_id] = min(MAX_GRAPH_SCORE, graph_scores_by_node[nb_id] + contrib)
                graph_scores_by_file[nb_fp] = min(MAX_GRAPH_SCORE, graph_scores_by_file[nb_fp] + contrib * 0.65)
                signals_by_node[nb_id].append(sig)
                signals_by_file[nb_fp].append(sig)

                nb_is_test = bool(nb_meta and '"is_test": true' in str(nb_meta).lower()) or (
                    "/tests/" in f"/{nb_fp.lower()}" or nb_fp.lower().startswith("tests/")
                )
                if nb_is_test and not seed_fp.lower().startswith("tests/"):
                    linked_test_files.add(nb_fp)
                if nb_id not in expanded_node_info:
                    expanded_node_info[nb_id] = (nb_id, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_is_test)

        explicit_test_task = (
            task_spec.intent == TaskIntent.ADD_TESTS
            or any("test" in f.lower() for f in task_spec.file_candidates)
        )
        desc_low = task_spec.task_description.lower()
        explicit_non_prod = any(k in desc_low for k in _EXPLICIT_NON_PROD_TRIGGERS)

        def _ctx_factor(file_path: str, is_test: bool) -> float:
            fac = 1.0
            if is_test and not explicit_test_task:
                if token_budget <= 2000:
                    fac *= 0.65
                else:
                    fac *= 0.88 if file_path in linked_test_files else 0.72
            if cfg.enable_vendor_attenuation and _is_vendored_path(file_path):
                if not any(v in desc_low for v in ("urllib3", "vendored", "vendor", "chardet")):
                    fac *= 0.62
            if cfg.enable_non_prod_attenuation and _is_non_prod_support_path(file_path):
                if not explicit_non_prod:
                    fac *= 0.50
            return fac

        ranked: list[HybridCandidate] = []
        seen_span_keys: set[tuple[str, int | None, int | None, str]] = set()

        for h in lexical_hits:
            skey = (h.file_path, h.start_line, h.end_line, h.node_id)
            if skey in seen_span_keys:
                continue
            seen_span_keys.add(skey)
            g_sc = max(graph_scores_by_node.get(h.node_id, 0.0), graph_scores_by_file.get(h.file_path, 0.0) * 0.7)
            g_sigs = tuple(
                sorted(
                    signals_by_node.get(h.node_id, []) or signals_by_file.get(h.file_path, []),
                    key=lambda x: -x.contribution,
                )[:5]
            )
            lit_sc = min(1.0, 0.7 + 0.15 * h.literal_match_count) if h.literal_match_count > 0 else 0.0
            cfac = _ctx_factor(h.file_path, h.is_test)
            final_sc = ((w_lex * h.lex_norm) + (w_graph * g_sc) + (W_LITERAL_BONUS * lit_sc)) * cfac
            source_lbl = "hybrid" if g_sc > 0.0 else "lexical"
            ev_state = g_sigs[0].evidence_type if g_sigs else ("LITERAL_EXACT" if h.literal_match_count > 0 else "LEXICAL_BM25F")
            parts = []
            if h.matched_terms:
                parts.append(f"BM25F[{', '.join(h.matched_terms[:5])}]")
            if h.matched_literals:
                parts.append(f"LIT[{', '.join(h.matched_literals[:3])}]")
            if g_sigs:
                top_g = g_sigs[0]
                parts.append(f"{top_g.evidence_type} {top_g.edge_kind} ({top_g.seed_qname})")

            ranked.append(
                HybridCandidate(
                    node_id=h.node_id, file_path=h.file_path, qualified_name=h.qualified_name,
                    node_kind=h.node_kind, language=h.language, start_line=h.start_line, end_line=h.end_line,
                    is_test=h.is_test, final_score=final_sc, lex_score=h.lex_norm, graph_score=g_sc,
                    literal_score=lit_sc, contextual_test_factor=cfac, retrieval_source=source_lbl,
                    evidence_state=ev_state, matched_terms=h.matched_terms, matched_literals=h.matched_literals,
                    graph_signals=g_sigs, reason=" + ".join(parts) or "BM25F lexical match",
                )
            )

        for nb_id, g_sc in sorted(graph_scores_by_node.items(), key=lambda x: -x[1])[:40]:
            if nb_id in lex_by_node or g_sc < 0.05:
                continue
            info = expanded_node_info.get(nb_id)
            if info is None:
                continue
            _, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_is_test = info
            skey = (nb_fp, nb_s, nb_e, nb_id)
            if skey in seen_span_keys:
                continue
            seen_span_keys.add(skey)
            g_sigs = tuple(sorted(signals_by_node.get(nb_id, []), key=lambda x: -x.contribution)[:5])
            cfac = _ctx_factor(nb_fp, nb_is_test)
            final_sc = (w_graph * g_sc) * cfac
            top_g = g_sigs[0] if g_sigs else None
            ranked.append(
                HybridCandidate(
                    node_id=nb_id, file_path=nb_fp, qualified_name=nb_qname,
                    node_kind=nb_kind, language=nb_lang, start_line=nb_s, end_line=nb_e,
                    is_test=nb_is_test, final_score=final_sc, lex_score=0.0, graph_score=g_sc,
                    literal_score=0.0, contextual_test_factor=cfac, retrieval_source="graph_expansion",
                    evidence_state=top_g.evidence_type if top_g else "INFERRED",
                    matched_terms=(), matched_literals=(), graph_signals=g_sigs,
                    reason=f"{top_g.evidence_type} {top_g.edge_kind} from {top_g.seed_qname}" if top_g else "Graph neighbor",
                )
            )

        ranked.sort(key=lambda c: (-c.final_score, -c.lex_score, -c.graph_score, c.file_path, c.start_line or 0))
        return tuple(ranked), ambig_diag[:25]

    def context(
        self,
        task_description: str,
        *,
        token_budget: int = 4000,
        surrounding_lines: int | None = None,
        config_override: V29DebugConfig | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        cfg = config_override or self._config
        surr = cfg.surrounding_lines if surrounding_lines is None else surrounding_lines

        with self._lock:
            if not self._delta_store.exists() or not self._lexical_store.exists():
                self.index(force_full=not self._delta_store.exists())

            spec = self._task_engine.understand(task_description)
            extra_terms = set(spec.entities) | set(spec.symbol_candidates)
            lex_hits = self._lexical_store.search_bm25f(
                task_description,
                top_k=cfg.lexical_top_k,
                enable_literals=cfg.enable_literals,
                extra_query_terms=extra_terms,
            )
            ranked, ambig_edges = self._rank(
                lexical_hits=lex_hits, task_spec=spec, token_budget=token_budget, cfg=cfg
            )
            file_hashes, built_at = self._get_file_hashes_cached()
            q_weights, _ = extract_query_terms_and_literals(task_description)
            query_terms = set(q_weights.keys()) | {t.lower() for t in extra_terms}

            packed = self._packer.pack(
                candidates=ranked,
                file_hashes=file_hashes,
                query_terms=query_terms,
                token_budget=token_budget,
                surrounding_lines=surr,
                enable_diversity_packing=cfg.enable_diversity_packing,
                enable_ast_drilldown=cfg.enable_ast_drilldown,
            )

            selected_file_set = set(packed["selected_files"])
            relationships: list[dict[str, Any]] = []
            seen_rel: set[tuple[str, str, str]] = set()
            for c in ranked:
                if c.file_path not in selected_file_set:
                    continue
                for sig in c.graph_signals:
                    rk = (sig.source_id, sig.target_id, sig.edge_kind)
                    if rk not in seen_rel:
                        seen_rel.add(rk)
                        relationships.append(sig.to_dict())

            stale_count = sum(1 for o in packed["omitted"] if o.get("reason") == "stale_or_unavailable")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            return {
                "contract_version": CONTEXT_CONTRACT_VERSION,
                "version": V29_DEBUG_VERSION,
                "task_spec": spec.to_dict(),
                "token_budget": token_budget,
                "tokens_used": packed["tokens_used"],
                "remaining_budget": packed["remaining_budget"],
                "ranked_files": packed["ranked_files"],
                "selected_files": packed["selected_files"],
                "selected_snippets": packed["selected_snippets"],
                "relationships": relationships[:100],
                "omitted": packed["omitted"],
                "uncertainties": {
                    "task_uncertainties": list(spec.unresolved_ambiguity) + list(spec.unknown_information),
                    "ambiguous_relationships": ambig_edges,
                    "stale_omitted_count": stale_count,
                },
                "freshness": {
                    "all_fresh": stale_count == 0,
                    "stale_omitted_count": stale_count,
                    "indexed_at_utc": built_at,
                },
                "diagnostics": {
                    "lexical_candidates_count": len(lex_hits),
                    "ranked_candidates_count": len(ranked),
                    "top_ranked_candidates": [c.to_dict() for c in ranked[:15]],
                },
                "rendered_context": packed["rendered_context"],
                "elapsed_ms": round(elapsed_ms, 2),
            }
