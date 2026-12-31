"""Isolated GraphLox v2.8 Research Candidate 01 (`v28-research-candidate-01`)."""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.graph_model import EdgeKind, EvidenceType, NodeKind, RepoGraph
from graphlox.product.repo_intel import CONTEXT_CONTRACT_VERSION
from graphlox.product.security import redact_secrets
from graphlox.product.storage import RepoGraphStore
from graphlox.product.sync import IncrementalSyncEngine, SyncResult
from graphlox.product.task_understanding import TaskIntent, TaskSpec, TaskUnderstandingEngine
from graphlox.product.v27.context_packer import (
    PackedFileBlock,
    _extract_file_imports,
    _find_enclosing_class_line,
    _merge_spans,
)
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
from graphlox.product.v27.lexical_index import (
    _STOPWORDS as _V27_STOPWORDS,
    HybridLexicalStore,
    LexicalHit,
    extract_query_terms_and_literals,
)

CANDIDATE_V28_VERSION = "2.8.0-rc1"

# RC-03: 2-letter English prose stopwords (preserving technical 2-letter code tokens: db, id, pk, fk, os, io, tz, qs, re, js, ts, ui)
_ENGLISH_2LETTER_STOPWORDS = frozenset({
    "am", "an", "as", "at", "be", "by", "do", "go", "he", "hi", "if", "in",
    "is", "it", "me", "my", "no", "of", "oh", "ok", "on", "or", "so", "to",
    "up", "us", "we",
})
V28_STOPWORDS = _V27_STOPWORDS | _ENGLISH_2LETTER_STOPWORDS

# RC-09: Common vendored third-party directory markers
_VENDOR_SEGMENTS = ("/vendor/", "/vendored/", "/_vendor/", "/third_party/", "/packages/urllib3/", "/packages/chardet/")

# RC-10: Non-production support directories (docs, examples, tutorials, benchmarks)
_NON_PROD_SUPPORT_SEGMENTS = (
    "/doc/", "/docs/", "/examples/", "/example/", "/tutorials/", "/tutorial/",
    "/bench/", "/benchmarks/", "/asv_bench/", "/scripts/",
)


def _is_vendored_path(file_path: str) -> bool:
    padded = f"/{file_path.replace(chr(92), '/').lower()}/"
    return any(seg in padded for seg in _VENDOR_SEGMENTS)


def _is_non_prod_support_path(file_path: str) -> bool:
    padded = f"/{file_path.replace(chr(92), '/').lower()}/"
    return any(seg in padded for seg in _NON_PROD_SUPPORT_SEGMENTS)


def _adaptive_weights_for_budget(token_budget: int, *, enable_adaptive: bool = True) -> tuple[float, float]:
    """Return (w_lex, w_graph) scaling smoothly with token budget (RC-05)."""
    if not enable_adaptive:
        return 0.72, 0.28
    if token_budget <= 1000:
        return 0.88, 0.12
    if token_budget <= 2000:
        return 0.82, 0.18
    return 0.72, 0.28


@dataclass(frozen=True, slots=True)
class CandidateV28Config:
    """Configuration and ablation switches for `v28-research-candidate-01`."""

    enable_graph_expansion: bool = True
    enable_literals: bool = True
    enable_evidence_weighting: bool = True
    enable_hub_damping: bool = True
    enable_diversity_packing: bool = True
    enable_budget_adaptive_graph: bool = True
    enable_vendor_attenuation: bool = True
    enable_non_prod_attenuation: bool = True
    surrounding_lines: int = 10
    lexical_top_k: int = 80
    max_seeds_to_expand: int = 8


class CandidateV28LexicalStore(HybridLexicalStore):
    """v2.8 lexical store with 2-letter English prose stopword filtering (RC-03).

    Reuses an existing `hybrid_lexical.sqlite` in `state_dir` when present (identical
    schema/contents, zero duplication), otherwise stores `hybrid_lexical_v28.sqlite`.
    """

    def __init__(self, state_dir: Path | str) -> None:
        super().__init__(state_dir)
        shared_lex = self._state_dir / "hybrid_lexical.sqlite"
        v28_lex = self._state_dir / "hybrid_lexical_v28.sqlite"
        self._db_path = shared_lex if (shared_lex.is_file() and not v28_lex.is_file()) else v28_lex

    def search_bm25f_v28(
        self,
        query_text: str,
        *,
        top_k: int = 80,
        enable_literals: bool = True,
        extra_query_terms: set[str] | None = None,
    ) -> tuple[LexicalHit, ...]:
        """Run BM25F while filtering 2-letter English prose stopwords (RC-03)."""
        # Clean 2-letter English prose stopwords from query without mutating v2.7's code
        q_weights, _ = extract_query_terms_and_literals(query_text)
        filtered_extra = {
            t for t in (extra_query_terms or set()) if t.lower() not in _ENGLISH_2LETTER_STOPWORDS
        }
        # Strip standalone 2-letter English prose words from query_text before calling BM25F
        cleaned_query = re.sub(
            r"\b(" + "|".join(sorted(_ENGLISH_2LETTER_STOPWORDS)) + r")\b",
            " ",
            query_text,
            flags=re.IGNORECASE,
        )
        return self.search_bm25f(
            cleaned_query,
            top_k=top_k,
            enable_literals=enable_literals,
            extra_query_terms=filtered_extra,
        )


class CandidateV28ContextPacker:
    """RC-04 clean verbatim context packer: zero synthetic inline comments inside `SOURCE:`."""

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

        # Collect enclosing classes into metadata header (NOT injected into verbatim SOURCE lines!)
        covered_set = set()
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
                body_parts.extend(f"{ln:4d} | {txt}" for ln, txt in imps)

        # Render strictly contiguous, 100% verbatim SOURCE blocks with exact line ranges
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
        token_budget: int = 4000,
        surrounding_lines: int = 10,
        enable_diversity_packing: bool = True,
    ) -> dict[str, Any]:
        by_file: dict[str, list[HybridCandidate]] = defaultdict(list)
        for c in candidates:
            if c.file_path:
                by_file[c.file_path].append(c)

        file_order = sorted(
            by_file.keys(),
            key=lambda fp: (-by_file[fp][0].final_score, -by_file[fp][0].lex_score, fp),
        )

        if not enable_diversity_packing:
            per_file_cap = token_budget
        elif token_budget <= 700:
            per_file_cap = int(token_budget * 0.95)
        elif token_budget <= 1200:
            per_file_cap = int(token_budget * 0.85)
        elif token_budget <= 2500:
            per_file_cap = int(token_budget * 0.58)
        else:
            per_file_cap = int(token_budget * 0.38)

        selected_blocks: list[PackedFileBlock] = []
        omitted: list[dict[str, Any]] = []
        used_tokens = 0
        include_imports = token_budget >= 1000
        sep_tokens = 3

        for fp in file_order:
            cands = by_file[fp]
            remaining = token_budget - used_tokens
            if remaining < 60:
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

            for c in cands[:6]:
                if c.start_line is not None and c.end_line is not None:
                    s_raw = max(1, min(c.start_line, n_lines))
                    e_raw = max(s_raw, min(c.end_line, n_lines))
                    if (e_raw - s_raw + 1) > 90:
                        e_raw = min(n_lines, s_raw + 75)
                else:
                    s_raw, e_raw = 1, min(n_lines, 55)
                s_exp = max(1, s_raw - surrounding_lines)
                e_exp = min(n_lines, e_raw + surrounding_lines)

                trial_spans = _merge_spans([*chosen_spans, (s_exp, e_exp)])
                trial_cands = [*chosen_cands, c]
                trial_txt = self._render_file_block_clean(
                    file_path=fp, language=c.language, live_sha=live_sha, lines=lines,
                    cands=trial_cands, merged_spans=trial_spans, include_imports=include_imports,
                )
                needed = self._tokenizer.count_tokens(trial_txt) + (sep_tokens if selected_blocks else 0)
                if needed <= file_budget and (used_tokens + needed) <= token_budget:
                    chosen_spans.append((s_exp, e_exp))
                    chosen_cands.append(c)
                    best_rendered = trial_txt
                    best_toks = needed
                    best_merged = trial_spans
                elif not chosen_cands:
                    for win_lines in (45, 30, 18, 10):
                        e_sh = min(e_exp, s_exp + win_lines - 1)
                        sh_txt = self._render_file_block_clean(
                            file_path=fp, language=c.language, live_sha=live_sha, lines=lines,
                            cands=[c], merged_spans=[(s_exp, e_sh)], include_imports=False,
                        )
                        sh_need = self._tokenizer.count_tokens(sh_txt) + (sep_tokens if selected_blocks else 0)
                        if sh_need <= remaining and (used_tokens + sh_need) <= token_budget:
                            chosen_spans = [(s_exp, e_sh)]
                            chosen_cands = [c]
                            best_rendered = sh_txt
                            best_toks = sh_need
                            best_merged = [(s_exp, e_sh)]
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
            "selected_files": sorted({b.file_path for b in selected_blocks}),
            "selected_snippets": snippets,
            "omitted": omitted,
            "rendered_context": rendered,
            "tokens_used": exact_tokens,
            "remaining_budget": max(0, token_budget - exact_tokens),
        }


class CandidateV28Engine:
    """Isolated `v28-research-candidate-01` engine addressing RC-03, RC-04, RC-05, RC-06, RC-08, RC-09."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir: Path | str | None = None,
        config: CandidateV28Config | None = None,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._config = config or CandidateV28Config()
        store = RepoGraphStore(self._root, backend="sqlite")
        if state_dir is not None:
            sd = Path(state_dir).resolve()
            store._state_dir = sd
            store._sqlite_path = sd / "repo_graph.sqlite"
            store._json_path = sd / "repo_graph.json"
            store._lock_path = sd / "sync.lock"
        self._sync_engine = IncrementalSyncEngine(self._root, store=store)
        self._lexical_store = CandidateV28LexicalStore(store.state_dir)
        self._task_engine = TaskUnderstandingEngine()
        self._tokenizer = TiktokenTokenizer()
        self._packer = CandidateV28ContextPacker(self._root, tokenizer=self._tokenizer)
        self._lock = threading.RLock()
        self._graph: RepoGraph | None = None
        # RC-06: mtime-keyed cache for file_hashes & built_at_utc
        self._fh_cache_mtime: float | None = None
        self._fh_cache: dict[str, str] = {}
        self._built_at_cache: str = ""

    @property
    def store(self) -> RepoGraphStore:
        return self._sync_engine.store

    @property
    def lexical_store(self) -> CandidateV28LexicalStore:
        return self._lexical_store

    def index(self, *, force_full: bool = False) -> SyncResult:
        with self._lock:
            res = self._sync_engine.sync(force_full=force_full, persist=True)
            self._graph = res.graph
            corpus_fp = f"{len(res.graph.file_hashes)}:{res.graph.built_at_utc}"
            lex_meta = self._lexical_store.get_meta()
            if force_full or not self._lexical_store.exists() or lex_meta.get("corpus_fingerprint") != corpus_fp:
                self._lexical_store.build_from_graph(res.graph, self._root)
            self._fh_cache_mtime = None
            return res

    def sync(self) -> SyncResult:
        return self.index(force_full=False)

    def _get_file_hashes_cached(self) -> tuple[dict[str, str], str]:
        if self._graph is not None:
            return self._graph.file_hashes, self._graph.built_at_utc
        sp = self._sync_engine.store.sqlite_path
        mtime = sp.stat().st_mtime if sp.is_file() else -1.0
        if self._fh_cache_mtime != mtime or not self._fh_cache:
            self._fh_cache = self._sync_engine.store.get_file_hashes_lazy()
            self._built_at_cache = self._sync_engine.store.get_meta_value_lazy("built_at_utc", "")
            self._fh_cache_mtime = mtime
        return self._fh_cache, self._built_at_cache

    def _rank_v28(
        self,
        *,
        lexical_hits: tuple[LexicalHit, ...],
        task_spec: TaskSpec,
        token_budget: int,
        cfg: CandidateV28Config,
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
                fmap = _file_node_ids_sqlite(self._sync_engine.store, seed_file_paths)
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
                edge_rows, deg_map = _query_graph_neighbors_sqlite(self._sync_engine.store, seed_ids, allowed_kinds)

            for r in edge_rows:
                src_id, tgt_id, direction, ekind, ev_type, conf, s_file, line_no = r[:8]
                nb_id, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_meta = r[8:16]
                seed_id = src_id if direction == "outgoing" else tgt_id
                seed_fp = seed_file_by_id.get(seed_id, "")
                # RC-08 FIX: Eliminate self-loops AND same-file boost so graph score reflects cross-file structure!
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

        def _ctx_factor(file_path: str, is_test: bool) -> float:
            fac = 1.0
            if is_test and not explicit_test_task:
                if token_budget <= 1000:
                    fac *= 0.68
                else:
                    fac *= 0.90 if file_path in linked_test_files else 0.72
            if cfg.enable_vendor_attenuation and _is_vendored_path(file_path):
                # Do not attenuate if user explicitly mentions the vendored library name
                if not any(v in desc_low for v in ("urllib3", "vendored", "vendor", "chardet")):
                    fac *= 0.65
            if cfg.enable_non_prod_attenuation and _is_non_prod_support_path(file_path):
                if not any(k in desc_low for k in ("doc/", "docs/", "tutorial", "example", "benchmark", "sphinx conf.py")):
                    fac *= 0.60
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
        config_override: CandidateV28Config | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        cfg = config_override or self._config
        surr = cfg.surrounding_lines if surrounding_lines is None else surrounding_lines

        with self._lock:
            if not self._sync_engine.store.exists() or not self._lexical_store.exists():
                self.index(force_full=not self._sync_engine.store.exists())

            t_u0 = time.perf_counter()
            spec = self._task_engine.understand(task_description)
            t_und_ms = (time.perf_counter() - t_u0) * 1000.0

            t_l0 = time.perf_counter()
            extra_terms = set(spec.entities) | set(spec.symbol_candidates)
            lex_hits = self._lexical_store.search_bm25f_v28(
                task_description,
                top_k=cfg.lexical_top_k,
                enable_literals=cfg.enable_literals,
                extra_query_terms=extra_terms,
            )
            t_lex_ms = (time.perf_counter() - t_l0) * 1000.0

            t_r0 = time.perf_counter()
            ranked, ambig_edges = self._rank_v28(
                lexical_hits=lex_hits, task_spec=spec, token_budget=token_budget, cfg=cfg
            )
            t_rank_ms = (time.perf_counter() - t_r0) * 1000.0

            file_hashes, built_at = self._get_file_hashes_cached()

            t_p0 = time.perf_counter()
            packed = self._packer.pack(
                candidates=ranked,
                file_hashes=file_hashes,
                token_budget=token_budget,
                surrounding_lines=surr,
                enable_diversity_packing=cfg.enable_diversity_packing,
            )
            t_pack_ms = (time.perf_counter() - t_p0) * 1000.0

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
                "version": CANDIDATE_V28_VERSION,
                "task_spec": spec.to_dict(),
                "token_budget": token_budget,
                "tokens_used": packed["tokens_used"],
                "remaining_budget": packed["remaining_budget"],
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
                    "stage_timings_ms": {
                        "understand_ms": round(t_und_ms, 2),
                        "lexical_bm25f_ms": round(t_lex_ms, 2),
                        "graph_rank_ms": round(t_rank_ms, 2),
                        "context_pack_ms": round(t_pack_ms, 2),
                        "total_ms": round(elapsed_ms, 2),
                    },
                },
                "rendered_context": packed["rendered_context"],
                "elapsed_ms": round(elapsed_ms, 2),
            }
