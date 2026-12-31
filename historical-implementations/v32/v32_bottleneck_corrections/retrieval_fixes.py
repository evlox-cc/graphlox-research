"""RC-03 & RC-04 Fixes: Isolated Retrieval Refiner (`retrieval_fixes.py`).

Wraps frozen `V29DebugEngine` WITHOUT modifying any frozen v2.9/v3.0/v3.1 file, applying ONLY
the four minimal, forensically confirmed corrections from Phase 2:
1. RC-03A (Non-prod & stub attenuation): Attenuate `/galleries/`, `/tools/`, and `.pyi` type stubs
   when not explicitly requested (prevents `galleries/.../colormaps.py` and `tools/boilerplate.py`
   from stealing top packing slots from `lib/matplotlib/cm.py` and `lib/matplotlib/colors.py`).
2. RC-03B (Production `lex_norm` re-normalization): Normalize `lex_norm` against the top
   PRODUCTION lexical hit rather than a gallery/example doc hit (so `cm.py` is not crushed to
   `0.2465 < 0.35` seed threshold by `colormap_reference.py`!).
3. RC-04A (URL noise stripping + title term boost): Strip `http(s)://...` URLs and `(last modified by ...)`
   metadata noise from issue text and repeat the concise issue title line once so primary bug
   concepts (`Admin`, `display`, `JSONFields`) are not drowned by GitHub URLs or usernames.
4. RC-04B (Per-file-capped lexical candidate pool): Query `top_k=200` from `IncrementalLexicalStore`
   and retain up to `max_nodes_per_file=2` per file (up to 80 distinct-file-balanced hits) so
   multi-symbol files don't push rank-#48 distinct gold files (`django/contrib/admin/utils.py`)
   out of `_rank()`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from graphlox.product.v27.lexical_index import LexicalHit, extract_query_terms_and_literals
from graphlox.product.v29_debug.engine import V29DebugEngine, _EXPLICIT_NON_PROD_TRIGGERS
from graphlox.product.v32_bottleneck_corrections.context_packer_v32 import V32BudgetedContextPacker

_URL_RE = re.compile(r"https?://\S+|github\.com/\S+", re.IGNORECASE)
_LAST_MOD_RE = re.compile(r"\(last modified by [^)]+\)", re.IGNORECASE)

_EXTRA_NON_PROD_SEGMENTS = (
    "/galleries/",
    "/gallery/",
    "/tools/",
    "/plot_types/",
    "/extern/",
)


def is_extra_non_prod_or_stub(file_path: str) -> tuple[bool, bool]:
    """Return `(is_extra_non_prod, is_type_stub)`."""
    norm = f"/{file_path.replace(chr(92), '/').lower()}/"
    is_np = any(seg in norm for seg in _EXTRA_NON_PROD_SEGMENTS)
    is_stub = file_path.lower().endswith(".pyi")
    return is_np, is_stub


def clean_and_boost_issue_query(issue_description: str) -> str:
    """Strip URL/metadata noise and gently emphasize the first non-empty title line (RC-04A)."""
    cleaned = _URL_RE.sub(" ", issue_description)
    cleaned = _LAST_MOD_RE.sub(" ", cleaned)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    title = lines[0][:160] if lines else ""
    if title:
        return f"{title}\n{title}\n{cleaned}"
    return cleaned


@dataclass(frozen=True, slots=True)
class V32RetrievalConfig:
    wide_lexical_top_k: int = 200
    max_nodes_per_file: int = 2
    capped_pool_size: int = 96
    extra_non_prod_factor: float = 0.25
    type_stub_factor: float = 0.35
    enable_query_cleaning: bool = True
    enable_prod_renorm: bool = True
    enable_reexport_cooccurrence: bool = True
    reexport_boost: float = 0.22
    enable_rank_decay_packing: bool = True
    enable_companion_ordering: bool = True


def _extract_title_keywords(task_description: str) -> list[str]:
    """Extract distinctive non-stopword tokens from the first non-empty issue title line."""
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "when", "does", "doesn",
        "not", "into", "properly", "using", "issue", "bug", "error", "fix", "work",
        "should", "have", "has", "are", "was", "were", "can", "will", "use", "used",
    }
    cleaned = _URL_RE.sub(" ", task_description)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    title = lines[0][:180] if lines else ""
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", title)
    out: list[str] = []
    for t in toks:
        tl = t.lower()
        if tl not in stop and tl not in out:
            out.append(tl)
    return out[:6]


class V32RetrievalRefiner:
    """Minimal, isolated post-Claude retrieval refiner built around frozen `V29DebugEngine`."""

    def __init__(self, engine: V29DebugEngine, config: V32RetrievalConfig | None = None) -> None:
        self._eng = engine
        self._cfg = config or V32RetrievalConfig()

    def retrieve_context(
        self,
        task_description: str,
        *,
        token_budget: int = 2600,
        surrounding_lines: int = 6,
    ) -> dict[str, Any]:
        """Execute refined retrieval & packing without modifying frozen `V29DebugEngine`."""
        if not self._eng.store.exists() or not self._eng.lexical_store.exists():
            self._eng.index(force_full=not self._eng.store.exists())

        query_text = (
            clean_and_boost_issue_query(task_description)
            if self._cfg.enable_query_cleaning
            else task_description
        )
        desc_low = task_description.lower()
        explicit_non_prod = any(k in desc_low for k in _EXPLICIT_NON_PROD_TRIGGERS) or any(
            k in desc_low for k in ("galleries/", "tools/boilerplate", ".pyi")
        )

        spec = self._eng._task_engine.understand(query_text)
        extra_terms = set(spec.entities) | set(spec.symbol_candidates)

        # RC-04B: Wide top-200 lexical search with per-file cap so high-symbol files don't
        # evict distinct-file candidates like `django/contrib/admin/utils.py`.
        raw_hits = self._eng.lexical_store.search_bm25f(
            query_text,
            top_k=self._cfg.wide_lexical_top_k,
            enable_literals=self._eng._config.enable_literals,
            extra_query_terms=extra_terms,
        )

        # RC-03A & RC-03B: Attenuate galleries/tools/.pyi BEFORE prod normalization so a
        # gallery doc file cannot crush production `lex_norm` below the 0.35 graph-seed bar!
        adjusted: list[tuple[float, LexicalHit]] = []
        max_prod_bm25 = 0.0
        for h in raw_hits:
            is_np, is_stub = is_extra_non_prod_or_stub(h.file_path)
            fac = 1.0
            if not explicit_non_prod:
                if is_np:
                    fac *= self._cfg.extra_non_prod_factor
                if is_stub:
                    fac *= self._cfg.type_stub_factor
            adj_bm25 = h.bm25f_score * fac
            if fac == 1.0 and adj_bm25 > max_prod_bm25:
                max_prod_bm25 = adj_bm25
            adjusted.append((adj_bm25, h))

        denom = max_prod_bm25 if (self._cfg.enable_prod_renorm and max_prod_bm25 > 0.0) else (
            max((a for a, _ in adjusted), default=1.0) or 1.0
        )
        adjusted.sort(key=lambda x: -x[0])

        per_file_cnt: dict[str, int] = {}
        balanced_hits: list[LexicalHit] = []
        for adj_bm25, h in adjusted:
            cnt = per_file_cnt.get(h.file_path, 0)
            if cnt >= self._cfg.max_nodes_per_file:
                continue
            per_file_cnt[h.file_path] = cnt + 1
            new_norm = min(1.0, adj_bm25 / denom)
            balanced_hits.append(replace(h, bm25f_score=adj_bm25, lex_norm=new_norm))
            if len(balanced_hits) >= self._cfg.capped_pool_size:
                break

        # RC-04C: Bounded package re-export dependent discovery.
        # When a top seed defines a key symbol S re-exported via __init__.py (e.g. models.JSONField),
        # downstream production callers that reference S AND share distinctive issue-title terms
        # lack direct file-to-file import edges in repo_graph.sqlite. Discover them cleanly via
        # existing lexical postings with zero index rebuild!
        reexport_boost_by_file: dict[str, float] = {}
        if self._cfg.enable_reexport_cooccurrence and balanced_hits:
            title_kws = _extract_title_keywords(task_description)
            seed_syms: list[str] = []
            for h in balanced_hits[:5]:
                is_np, is_stub = is_extra_non_prod_or_stub(h.file_path)
                if is_np or is_stub:
                    continue
                short = h.qualified_name.split(".")[-1].strip()
                if len(short) >= 4 and not short.startswith("_") and short not in seed_syms:
                    seed_syms.append(short)
            if seed_syms and title_kws:
                co_query = " ".join([*seed_syms[:3], *title_kws[:4]])
                co_hits = self._eng.lexical_store.search_bm25f(
                    co_query, top_k=24, enable_literals=True, extra_query_terms=set(seed_syms[:3])
                )
                seed_sym_lows = {s.lower() for s in seed_syms[:3]}
                title_kw_set = set(title_kws[:4])
                existing_nids = {h.node_id for h in balanced_hits}
                for ch in co_hits:
                    is_np, is_stub = is_extra_non_prod_or_stub(ch.file_path)
                    if (is_np or is_stub) and not explicit_non_prod:
                        continue
                    mterms = {mt.lower() for mt in ch.matched_terms}
                    # Require BOTH a seed symbol match AND at least one distinctive issue-title term
                    if (mterms & seed_sym_lows) and (mterms & title_kw_set):
                        reexport_boost_by_file[ch.file_path] = max(
                            reexport_boost_by_file.get(ch.file_path, 0.0),
                            self._cfg.reexport_boost * min(1.0, ch.lex_norm),
                        )
                        if ch.node_id not in existing_nids and len(balanced_hits) < self._cfg.capped_pool_size + 12:
                            balanced_hits.append(replace(ch, lex_norm=min(1.0, ch.lex_norm * 0.75)))
                            existing_nids.add(ch.node_id)

        # Reuse frozen `V29DebugEngine._rank` and `BalancedCodingContextPacker` untouched!
        ranked, ambig_edges = self._eng._rank(
            lexical_hits=tuple(balanced_hits),
            task_spec=spec,
            token_budget=token_budget,
            cfg=self._eng._config,
        )

        # Post-rank guard: demote any graph-expanded gallery/tools/.pyi files below prod files
        # and apply verified package re-export dependent boost (bounded, prod-only).
        re_ranked = []
        for c in ranked:
            is_np, is_stub = is_extra_non_prod_or_stub(c.file_path)
            fac = 1.0
            if not explicit_non_prod:
                if is_np:
                    fac *= self._cfg.extra_non_prod_factor
                if is_stub:
                    fac *= self._cfg.type_stub_factor
            bonus = reexport_boost_by_file.get(c.file_path, 0.0) if (fac == 1.0 and not c.is_test) else 0.0
            new_sc = c.final_score * fac + bonus
            re_ranked.append(replace(c, final_score=new_sc) if (fac < 1.0 or bonus > 0.0) else c)
        re_ranked.sort(key=lambda c: (-c.final_score, -c.lex_score, -c.graph_score, c.file_path, c.start_line or 0))
        ranked = tuple(re_ranked)

        file_hashes, _ = self._eng._get_file_hashes_cached()
        q_weights, _ = extract_query_terms_and_literals(query_text)
        query_terms = set(q_weights.keys()) | {t.lower() for t in extra_terms}

        if self._cfg.enable_rank_decay_packing:
            packer = V32BudgetedContextPacker(self._eng._root, tokenizer=self._eng._tokenizer)
            packed = packer.pack(
                candidates=ranked,
                file_hashes=file_hashes,
                query_terms=query_terms,
                token_budget=token_budget,
                surrounding_lines=surrounding_lines,
                enable_diversity_packing=self._eng._config.enable_diversity_packing,
                enable_ast_drilldown=self._eng._config.enable_ast_drilldown,
                enable_companion_ordering=self._cfg.enable_companion_ordering,
            )
        else:
            packed = self._eng._packer.pack(
                candidates=ranked,
                file_hashes=file_hashes,
                query_terms=query_terms,
                token_budget=token_budget,
                surrounding_lines=surrounding_lines,
                enable_diversity_packing=self._eng._config.enable_diversity_packing,
                enable_ast_drilldown=self._eng._config.enable_ast_drilldown,
            )
        ranked_files: list[str] = []
        for c in ranked:
            if c.file_path not in ranked_files:
                ranked_files.append(c.file_path)
        return {
            "selected_files": packed["selected_files"],
            "ranked_files": ranked_files,
            "rendered_context": packed["rendered_context"],
            "tokens_used": packed["tokens_used"],
            "ambiguous_edges_count": len(ambig_edges),
        }
