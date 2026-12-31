"""RQ-A: Independent dependency-edge rendering and selection strategies for ADCO v1.3."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from graphlox.adco_v121.intelligence import ADCOv121IntelligenceResult
from graphlox.adco_v121.rendering import deduplicated_induced_edges
from graphlox.adco_v13.config import EdgeRenderingStrategy
from graphlox.interfaces.tokenizer import TokenizerInterface
from graphlox.models import CodeGraph, ContextTier

_REL_TYPE_PRIORITY: dict[str, float] = {
    "calls": 1.0,
    "inherits": 0.9,
    "imports": 0.75,
    "contains": 0.65,
    "tests": 0.50,
}


@dataclass(frozen=True, slots=True)
class EdgeRenderResult:
    """Rendered dependency-edge section plus exact accounting metadata."""

    strategy: EdgeRenderingStrategy
    rendered_section: str
    token_count: int
    total_induced_edges: int
    represented_edges: int
    omitted_edges: int
    represented_triples: tuple[tuple[str, str, str], ...]


def _short_symbol_label(graph: CodeGraph, symbol_id: str, disambiguate_counts: Mapping[str, int]) -> str:
    sym = graph.get_symbol(symbol_id)
    if sym is None:
        return symbol_id
    qname = sym.qualified_name or sym.name
    # Keep last two dotted components (e.g. QuerySet.filter) unless ambiguous in active set
    parts = qname.split(".")
    short = ".".join(parts[-2:]) if len(parts) >= 2 else qname
    if disambiguate_counts.get(short, 0) > 1:
        sf = graph.get_source_file(sym.file_id)
        if sf is not None:
            return f"{sf.relative_path}:{qname}"
        return qname
    return short


def render_dependency_edges_v13(
    *,
    graph: CodeGraph,
    active_state: Mapping[str, ContextTier],
    strategy: EdgeRenderingStrategy,
    tokenizer: TokenizerInterface,
    intel: ADCOv121IntelligenceResult | None = None,
    top_k: int = 12,
) -> EdgeRenderResult:
    """Render induced dependency edges under Variants A, B, C, or D deterministically."""
    induced = deduplicated_induced_edges(graph, active_state)
    total_n = len(induced)
    if total_n == 0:
        return EdgeRenderResult(
            strategy=strategy,
            rendered_section="",
            token_count=0,
            total_induced_edges=0,
            represented_edges=0,
            omitted_edges=0,
            represented_triples=(),
        )

    # Variant A: Exact v1.2.1 verbose format
    if strategy == EdgeRenderingStrategy.VERBOSE_V121:
        sec = "# Preserved Dependencies\n" + "\n".join(line for _, line in induced)
        return EdgeRenderResult(
            strategy=strategy,
            rendered_section=sec,
            token_count=tokenizer.count_tokens(sec),
            total_induced_edges=total_n,
            represented_edges=total_n,
            omitted_edges=0,
            represented_triples=tuple(triple for triple, _ in induced),
        )

    # Build disambiguation counts for active symbols
    active_sids = {sid for sid, t in active_state.items() if t > ContextTier.EXCLUDED}
    short_counts: dict[str, int] = defaultdict(int)
    for sid in active_sids:
        sym = graph.get_symbol(sid)
        if sym is not None:
            qname = sym.qualified_name or sym.name
            parts = qname.split(".")
            short = ".".join(parts[-2:]) if len(parts) >= 2 else qname
            short_counts[short] += 1

    # Variant D (TOP_K_COMPACT): Separate relevance-ranked edge selection policy
    selected_triples: Sequence[tuple[str, str, str]]
    if strategy == EdgeRenderingStrategy.TOP_K_COMPACT and total_n > top_k:
        lex_scores = intel.lexical_scores if intel is not None else {}
        ppr_scores = intel.ppr_scores if intel is not None else {}

        def _edge_rank_key(triple: tuple[str, str, str]) -> tuple[float, str, str, str]:
            u, rtype, v = triple
            t_u = int(active_state.get(u, ContextTier.EXCLUDED))
            t_v = int(active_state.get(v, ContextTier.EXCLUDED))
            tier_bonus = 0.25 if (t_u == 3 or t_v == 3) else 0.0
            rel_s = 0.5 * (lex_scores.get(u, 0.0) + lex_scores.get(v, 0.0))
            ppr_s = 0.3 * (ppr_scores.get(u, 0.0) + ppr_scores.get(v, 0.0))
            type_s = 0.2 * _REL_TYPE_PRIORITY.get(rtype, 0.5)
            score = rel_s + ppr_s + type_s + tier_bonus
            return (-score, u, rtype, v)

        ranked = sorted((triple for triple, _ in induced), key=_edge_rank_key)
        selected_triples = tuple(sorted(ranked[: max(1, top_k)]))
    else:
        selected_triples = tuple(triple for triple, _ in induced)

    # Variant B: Compact qualified-name lines (preserves 100% edges, direction, type)
    if strategy == EdgeRenderingStrategy.COMPACT_QNAME:
        lines = [
            f"{_short_symbol_label(graph, u, short_counts)} -{rtype}-> {_short_symbol_label(graph, v, short_counts)}"
            for u, rtype, v in selected_triples
        ]
        sec = "# Dependencies\n" + "\n".join(lines)
        return EdgeRenderResult(
            strategy=strategy,
            rendered_section=sec,
            token_count=tokenizer.count_tokens(sec),
            total_induced_edges=total_n,
            represented_edges=len(selected_triples),
            omitted_edges=total_n - len(selected_triples),
            represented_triples=tuple(selected_triples),
        )

    # Variants C & D: Grouped adjacency by (source, rel_type)
    grouped: dict[tuple[str, str], list[str]] = defaultdict(list)
    for u, rtype, v in selected_triples:
        u_lbl = _short_symbol_label(graph, u, short_counts)
        v_lbl = _short_symbol_label(graph, v, short_counts)
        if v_lbl not in grouped[(u_lbl, rtype)]:
            grouped[(u_lbl, rtype)].append(v_lbl)

    lines = [
        f"{u_lbl} -> {rtype}: {', '.join(sorted(targets))}"
        for (u_lbl, rtype), targets in sorted(grouped.items())
    ]
    header = (
        f"# Dependencies ({len(selected_triples)}/{total_n} top)"
        if len(selected_triples) < total_n
        else "# Dependencies"
    )
    sec = header + "\n" + "\n".join(lines)
    return EdgeRenderResult(
        strategy=strategy,
        rendered_section=sec,
        token_count=tokenizer.count_tokens(sec),
        total_induced_edges=total_n,
        represented_edges=len(selected_triples),
        omitted_edges=total_n - len(selected_triples),
        represented_triples=tuple(selected_triples),
    )
