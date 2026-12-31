"""ADCO v1.3 Context Efficiency Engine.

Cleanly wraps frozen ADCO v1.2.1 intelligence and block rendering while enabling
independent experimental control of:
  - RQ-A: Dependency-edge rendering / selection (`edge_renderer.py`)
  - RQ-B: Task-aware test-file selection (`test_selector.py`)
  - RQ-C: Precision-aware early stopping (`stopping_policy.py`)

When configured as V0 (`config.is_v0_reference()`), delegates directly to the frozen
ADCO v1.2.1 assembler to guarantee 100% parity with the reference baseline.
"""

from __future__ import annotations

import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from graphlox.adco_v121.anchors import select_anchor_v121
from graphlox.adco_v121.assembly import ADCOv121Assembler
from graphlox.adco_v121.engine import (
    build_strict_bundle_v121,
    find_span_containment_pairs_v121,
    merge_state,
)
from graphlox.adco_v121.intelligence import ADCOv121IntelligenceResult, generate_candidates_v121
from graphlox.adco_v121.models import AnchorKind, SymbolRole
from graphlox.adco_v121.objective import ADCOv121ObjectiveEvaluator
from graphlox.adco_v121.rendering import ADCOv121BlockTokenizer, deduplicated_edges_for_universe
from graphlox.adco_v13.config import (
    ADCOv13Config,
    EdgeRenderingStrategy,
    TestSelectionStrategy,
)
from graphlox.adco_v13.edge_renderer import EdgeRenderResult, render_dependency_edges_v13
from graphlox.adco_v13.stopping_policy import (
    check_candidate_stopping,
    check_pre_step_stopping,
    compute_identifier_coverage,
)
from graphlox.adco_v13.test_selector import (
    TestPolicyDecision,
    evaluate_test_selection_policy,
    is_test_symbol,
)
from graphlox.assembly.models import AssemblyConfig, AssemblyMode
from graphlox.assembly.renderer import _render_banner
from graphlox.intelligence.expansion import TaskKind
from graphlox.interfaces.tokenizer import TokenizerInterface
from graphlox.models import CodeGraph, ContextTier
from graphlox.optimization.tokenizer import BLOCK_SEPARATOR, TiktokenTokenizer


@dataclass(frozen=True, slots=True)
class ADCOv13Result:
    """Complete structured output and diagnostic telemetry of an ADCO v1.3 run."""

    config: ADCOv13Config
    task_text: str
    task_kind: TaskKind
    token_budget: int
    rendered_text: str
    total_tokens: int
    block_tokens: int
    edge_result: EdgeRenderResult
    test_policy: TestPolicyDecision
    selected_state: dict[str, ContextTier]
    selected_files: tuple[str, ...]
    selected_symbols: tuple[str, ...]
    test_files_selected: tuple[str, ...]
    test_blocks_count: int
    test_tokens_count: int
    stopping_reason: str
    ident_coverage: float
    matchable_coverage: float
    objective_value: float
    budget_utilization_pct: float
    intelligence_seconds: float
    selection_seconds: float
    total_seconds: float
    marginal_gain_trace: tuple[float, ...]

    def to_metrics_dict(self) -> dict[str, Any]:
        return {
            "variant_id": self.config.variant_id,
            "edge_strategy": self.config.edge_strategy.value,
            "test_strategy": self.config.test_strategy.value,
            "stopping_strategy": self.config.stopping_strategy.value,
            "task_kind": self.task_kind.value,
            "token_budget": self.token_budget,
            "total_tokens": self.total_tokens,
            "block_tokens": self.block_tokens,
            "edge_tokens": self.edge_result.token_count,
            "edge_token_pct": round(self.edge_result.token_count / max(1, self.total_tokens) * 100.0, 2),
            "total_induced_edges": self.edge_result.total_induced_edges,
            "represented_edges": self.edge_result.represented_edges,
            "omitted_edges": self.edge_result.omitted_edges,
            "num_blocks": len(self.selected_state),
            "num_files": len(self.selected_files),
            "num_test_files": len(self.test_files_selected),
            "test_blocks_count": self.test_blocks_count,
            "test_tokens_count": self.test_tokens_count,
            "test_token_pct": round(self.test_tokens_count / max(1, self.total_tokens) * 100.0, 2),
            "stopping_reason": self.stopping_reason,
            "ident_coverage": round(self.ident_coverage, 4),
            "matchable_coverage": round(self.matchable_coverage, 4),
            "objective_value": round(self.objective_value, 6),
            "budget_utilization_pct": round(self.budget_utilization_pct, 2),
            "intelligence_seconds": round(self.intelligence_seconds, 4),
            "selection_seconds": round(self.selection_seconds, 4),
            "total_seconds": round(self.total_seconds, 4),
        }


class ADCOv13Engine:
    """Modular ADCO v1.3 context selection & rendering engine."""

    def __init__(
        self,
        *,
        config: ADCOv13Config | None = None,
        tokenizer: TokenizerInterface | None = None,
    ) -> None:
        self._config = config or ADCOv13Config()
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._block_tok = ADCOv121BlockTokenizer(
            self._tokenizer,
            use_compact_class_tier2=self._config.base_v121_config.use_compact_class_tier2,
        )
        self._v121_assembler = ADCOv121Assembler(
            config=self._config.base_v121_config,
            tokenizer=self._tokenizer,
        )

    @property
    def config(self) -> ADCOv13Config:
        return self._config

    @property
    def block_tokenizer(self) -> ADCOv121BlockTokenizer:
        return self._block_tok

    def build_context(
        self,
        *,
        graph: CodeGraph,
        task_text: str,
        token_budget: int,
        task_kind: TaskKind = TaskKind.BUG_FIX,
        explicit_constraints: Sequence[str] = (),
        precomputed_intel: ADCOv121IntelligenceResult | None = None,
    ) -> ADCOv13Result:
        t0 = time.perf_counter()
        cfg = self._config
        v121_cfg = cfg.base_v121_config

        if precomputed_intel is not None:
            intel = precomputed_intel
            t_intel = 0.0
        else:
            ti0 = time.perf_counter()
            intel = generate_candidates_v121(
                graph,
                task_text,
                task_kind=task_kind,
                explicit_constraints=explicit_constraints,
                config=v121_cfg,
                use_fast_engine=cfg.use_fast_engine,
            )
            t_intel = time.perf_counter() - ti0

        ts0 = time.perf_counter()

        # V0 exact reference delegation
        if cfg.is_v0_reference():
            turn = self._v121_assembler.assemble_turn(
                graph=graph,
                task_text=task_text,
                assembly_config=AssemblyConfig(
                    mode=AssemblyMode.FRESH_RENDER, token_budget=token_budget
                ),
                task_kind=task_kind,
                explicit_constraints=explicit_constraints,
                intelligence=intel,
            )
            state = dict(turn.adco_result.final_state)
            edge_res = render_dependency_edges_v13(
                graph=graph,
                active_state=state,
                strategy=EdgeRenderingStrategy.VERBOSE_V121,
                tokenizer=self._tokenizer,
                intel=intel,
                top_k=cfg.edge_top_k,
            )
            test_pol = evaluate_test_selection_policy(
                graph=graph, intel=intel, task_text=task_text, task_kind=task_kind, config=cfg
            )
            ev = ADCOv121ObjectiveEvaluator(intel, v121_cfg)
            req_best = ev.build_incremental_coverage(state)
            t_sel = time.perf_counter() - ts0
            return self._finalize_result(
                graph=graph,
                intel=intel,
                task_text=task_text,
                task_kind=task_kind,
                token_budget=token_budget,
                rendered_text=turn.rendered_text,
                total_tokens=turn.context.total_tokens,
                state=state,
                edge_res=edge_res,
                test_pol=test_pol,
                stopping_reason=turn.adco_result.stopping_reason,
                ident_cov=compute_identifier_coverage(intel, ev, req_best),
                match_cov=ev.matchable_coverage_from_best(req_best),
                obj_val=turn.adco_result.objective_value,
                t_intel=t_intel,
                t_sel=t_sel,
                t_total=time.perf_counter() - t0,
                marginal_trace=(),
            )

        # ------------------------------------------------------------------
        # ADCO v1.3 Modular Selection Pipeline
        # ------------------------------------------------------------------
        test_pol = evaluate_test_selection_policy(
            graph=graph, intel=intel, task_text=task_text, task_kind=task_kind, config=cfg
        )
        evaluator = ADCOv121ObjectiveEvaluator(intel, v121_cfg)
        banner = _render_banner(graph.repo_id, include_provenance_headers=True)
        banner_toks = self._block_tok.count_rendered(banner)
        delta_bpe = math.ceil(v121_cfg.bpe_safety_margin * token_budget)

        # Reserve compact edge budget overhead estimate (exact check performed at final render)
        edge_header_toks = self._tokenizer.count_tokens(f"{BLOCK_SEPARATOR}# Dependencies\n")
        working_budget = max(0, token_budget - banner_toks - edge_header_toks - delta_bpe)

        universe_sorted = sorted(intel.closed_universe_ids)
        containment_pairs = find_span_containment_pairs_v121(graph, set(universe_sorted))
        conflict_adj: dict[str, list[str]] = {}
        for a, b in containment_pairs:
            conflict_adj.setdefault(a, []).append(b)
            conflict_adj.setdefault(b, []).append(a)

        # Estimate per-edge token cost according to edge strategy during greedy selection
        use_compact_edge_cost = cfg.edge_strategy != EdgeRenderingStrategy.VERBOSE_V121
        edge_adj: dict[str, list[tuple[str, tuple[str, str, str], int]]] = {}
        for triple, eline in deduplicated_edges_for_universe(graph, set(universe_sorted)):
            u_s, _, v_s = triple
            if cfg.edge_strategy == EdgeRenderingStrategy.VERBOSE_V121:
                etok = self._block_tok.edge_line_tokens(eline)
            elif cfg.edge_strategy == EdgeRenderingStrategy.COMPACT_QNAME:
                etok = max(4, self._block_tok.edge_line_tokens(eline) // 2)
            else:
                # Grouped adjacency / top-K averages ~14 tokens per edge vs ~34 verbose
                etok = max(3, int(self._block_tok.edge_line_tokens(eline) * 0.40))
            edge_adj.setdefault(u_s, []).append((v_s, triple, etok))
            if v_s != u_s:
                edge_adj.setdefault(v_s, []).append((u_s, triple, etok))

        # Seed anchor (only non-excluded primary implementation symbol when test filter active)
        state: dict[str, ContextTier] = {}
        anchor_spec = select_anchor_v121(
            graph=graph,
            intel=intel,
            evaluator=evaluator,
            block_tok=self._block_tok,
            working_budget=working_budget,
            zone1_tiers={},
            zone1_block_ids={},
            config=v121_cfg,
            include_edges=not use_compact_edge_cost,
        )
        if (
            anchor_spec.kind == AnchorKind.ANCHOR_TIER3
            and anchor_spec.target_symbol_id is not None
            and anchor_spec.target_symbol_id not in test_pol.excluded_test_ids
        ):
            b_anc = build_strict_bundle_v121(
                intel, anchor_spec.target_symbol_id, ContextTier.TIER_3_FULL_CODE, state
            )
            anc_cost = sum(
                self._block_tok.block_tokens_with_sep(graph, s, t) for s, t in b_anc.items()
            )
            if anc_cost <= working_budget:
                state = merge_state(state, b_anc)

        t3_nodes: set[str] = {
            sid for sid, t in state.items() if t == ContextTier.TIER_3_FULL_CODE
        }
        active_nodes: set[str] = set(state)
        active_files: set[str] = set()
        for sid in state:
            sym = graph.get_symbol(sid)
            if sym is not None:
                active_files.add(sym.file_id)

        active_edge_triples: set[tuple[str, str, str]] = set()
        used = sum(self._block_tok.block_tokens_with_sep(graph, s, t) for s, t in state.items())
        for sid in active_nodes:
            for other, triple, etok in edge_adj.get(sid, ()):
                if other in active_nodes and triple not in active_edge_triples:
                    active_edge_triples.add(triple)
                    if cfg.edge_strategy != EdgeRenderingStrategy.TOP_K_COMPACT or len(active_edge_triples) <= cfg.edge_top_k:
                        used += etok

        test_tokens_used = sum(
            self._block_tok.block_tokens_with_sep(graph, s, t)
            for s, t in state.items()
            if s in test_pol.test_symbol_ids
        )
        max_test_toks = int(working_budget * cfg.max_test_budget_share)

        req_best = evaluator.build_incremental_coverage(state)
        stopping_reason = "no_feasible_candidates"
        marginal_trace: list[float] = []

        while True:
            rem = working_budget - used
            if rem <= 0:
                stopping_reason = "budget_exhausted"
                break

            # Pre-step coverage stopping check (RQ-C)
            pre_stop = check_pre_step_stopping(
                state=state,
                t3_nodes=t3_nodes,
                intel=intel,
                evaluator=evaluator,
                req_best=req_best,
                config=cfg,
            )
            if pre_stop.should_stop:
                stopping_reason = pre_stop.reason
                break

            best_key: tuple[float, float, int, str, int] | None = None
            best_bundle: dict[str, ContextTier] | None = None
            best_dc = 0
            best_df = 0.0
            best_adds_new = False
            had_budget_fitting_move = False
            had_positive_gain_move = False

            for sid in universe_sorted:
                if sid in test_pol.excluded_test_ids:
                    continue
                cur_t = state.get(sid, ContextTier.EXCLUDED)
                for ell in intel.eligible_tiers.get(sid, ()):
                    if ell <= cur_t:
                        continue
                    b_cand = build_strict_bundle_v121(intel, sid, ell, state)
                    if not b_cand:
                        continue

                    # Conditional test budget cap (Strategy D)
                    if (
                        cfg.test_strategy == TestSelectionStrategy.CONDITIONAL_UTILITY
                        and not test_pol.explicit_test_intent
                        and sid in test_pol.test_symbol_ids
                    ):
                        cand_test_cost = self._block_tok.block_tokens_with_sep(graph, sid, ell)
                        if test_tokens_used + cand_test_cost > max_test_toks:
                            continue

                    # Span conflict check
                    conflict = False
                    cand_t3 = [s for s, t in b_cand.items() if t == ContextTier.TIER_3_FULL_CODE]
                    if cand_t3:
                        cand_t3_set = set(cand_t3)
                        for s in cand_t3:
                            for partner in conflict_adj.get(s, ()):
                                if partner in t3_nodes or (partner in cand_t3_set and partner != s):
                                    conflict = True
                                    break
                            if conflict:
                                break
                    if conflict:
                        continue

                    # Incremental token cost
                    dc = 0
                    newly_active: set[str] | None = None
                    for b_sid, new_t in b_cand.items():
                        old_t = state.get(b_sid, ContextTier.EXCLUDED)
                        if new_t <= old_t:
                            continue
                        old_c = self._block_tok.block_tokens_with_sep(graph, b_sid, old_t) if old_t > ContextTier.EXCLUDED else 0
                        new_c = self._block_tok.block_tokens_with_sep(graph, b_sid, new_t)
                        dc += new_c - old_c
                        if old_t == ContextTier.EXCLUDED:
                            if newly_active is None:
                                newly_active = {b_sid}
                            else:
                                newly_active.add(b_sid)

                    if newly_active:
                        seen_e: set[tuple[str, str, str]] = set()
                        for n_sid in newly_active:
                            for other_sid, triple, etok in edge_adj.get(n_sid, ()):
                                if (
                                    triple not in active_edge_triples
                                    and triple not in seen_e
                                    and (other_sid in active_nodes or other_sid in newly_active)
                                ):
                                    seen_e.add(triple)
                                    if cfg.edge_strategy != EdgeRenderingStrategy.TOP_K_COMPACT or (
                                        len(active_edge_triples) + len(seen_e) <= cfg.edge_top_k
                                    ):
                                        dc += etok

                    if dc <= 0 or dc > rem:
                        continue
                    had_budget_fitting_move = True

                    # Raw marginal gain scaled by test-selection multiplier (RQ-B)
                    raw_df = evaluator.marginal_gain_incremental(state, req_best, b_cand)
                    mult = test_pol.utility_multipliers.get(sid, 1.0)
                    df = raw_df * mult
                    if df <= 0.0:
                        continue
                    had_positive_gain_move = True
                    density = df / dc
                    if density < v121_cfg.epsilon_util:
                        continue

                    # Track whether this candidate introduces a new file or improves req coverage
                    sym_obj = graph.get_symbol(sid)
                    adds_new_file = sym_obj is not None and sym_obj.file_id not in active_files
                    key = (-density, -df, dc, sid, int(ell))
                    if best_key is None or key < best_key:
                        best_key = key
                        best_bundle = b_cand
                        best_dc = dc
                        best_df = df
                        best_adds_new = adds_new_file

            if best_bundle is None:
                if not had_budget_fitting_move:
                    stopping_reason = "budget_exhausted"
                elif had_positive_gain_move:
                    stopping_reason = "marginal_utility_floor"
                else:
                    stopping_reason = "no_positive_gain"
                break

            # Candidate-level precision stopping check (RQ-C)
            cand_stop = check_candidate_stopping(
                state=state,
                t3_nodes=t3_nodes,
                best_df=best_df,
                best_dc=best_dc,
                best_adds_new_file_or_req=best_adds_new,
                intel=intel,
                config=cfg,
            )
            if cand_stop.should_stop:
                stopping_reason = cand_stop.reason
                break

            # Commit accepted bundle
            new_act: list[str] = []
            for b_sid, new_t in best_bundle.items():
                old_t = state.get(b_sid, ContextTier.EXCLUDED)
                if new_t > old_t:
                    if b_sid in test_pol.test_symbol_ids:
                        old_tc = self._block_tok.block_tokens_with_sep(graph, b_sid, old_t) if old_t > ContextTier.EXCLUDED else 0
                        test_tokens_used += self._block_tok.block_tokens_with_sep(graph, b_sid, new_t) - old_tc
                    state[b_sid] = new_t
                    if new_t == ContextTier.TIER_3_FULL_CODE:
                        t3_nodes.add(b_sid)
                    if old_t == ContextTier.EXCLUDED:
                        active_nodes.add(b_sid)
                        new_act.append(b_sid)
                        so = graph.get_symbol(b_sid)
                        if so is not None:
                            active_files.add(so.file_id)
            if new_act:
                for n_sid in new_act:
                    for other_sid, triple, _ in edge_adj.get(n_sid, ()):
                        if other_sid in active_nodes:
                            active_edge_triples.add(triple)
            evaluator.update_incremental_coverage(req_best, best_bundle)
            used += best_dc
            marginal_trace.append(round(best_df, 6))

        # Final deterministic rendering + strict budget enforcement
        rendered_text, total_tokens, edge_res = self._render_with_budget_guard(
            graph=graph,
            banner=banner,
            state=state,
            intel=intel,
            token_budget=token_budget,
            evaluator=evaluator,
        )
        t_sel = time.perf_counter() - ts0
        req_best_final = evaluator.build_incremental_coverage(state)
        return self._finalize_result(
            graph=graph,
            intel=intel,
            task_text=task_text,
            task_kind=task_kind,
            token_budget=token_budget,
            rendered_text=rendered_text,
            total_tokens=total_tokens,
            state=state,
            edge_res=edge_res,
            test_pol=test_pol,
            stopping_reason=stopping_reason,
            ident_cov=compute_identifier_coverage(intel, evaluator, req_best_final),
            match_cov=evaluator.matchable_coverage_from_best(req_best_final),
            obj_val=evaluator.evaluate(state),
            t_intel=t_intel,
            t_sel=t_sel,
            t_total=time.perf_counter() - t0,
            marginal_trace=tuple(marginal_trace),
        )

    def _render_with_budget_guard(
        self,
        *,
        graph: CodeGraph,
        banner: str,
        state: dict[str, ContextTier],
        intel: ADCOv121IntelligenceResult,
        token_budget: int,
        evaluator: ADCOv121ObjectiveEvaluator,
    ) -> tuple[str, int, EdgeRenderResult]:
        cfg = self._config

        def _compose(cur_state: Mapping[str, ContextTier]) -> tuple[str, int, EdgeRenderResult]:
            ordered = sorted(
                ((sid, tier) for sid, tier in cur_state.items() if tier > ContextTier.EXCLUDED),
                key=lambda item: (
                    (graph.get_source_file(graph.get_symbol(item[0]).file_id).relative_path
                     if graph.get_symbol(item[0]) and graph.get_source_file(graph.get_symbol(item[0]).file_id)
                     else item[0]),
                    item[0],
                ),
            )
            parts = [banner]
            for sid, tier in ordered:
                bt = self._block_tok.render_block(graph, sid, tier)
                if bt:
                    parts.append(bt)
            edge_res = render_dependency_edges_v13(
                graph=graph,
                active_state=cur_state,
                strategy=cfg.edge_strategy,
                tokenizer=self._tokenizer,
                intel=intel,
                top_k=cfg.edge_top_k,
            )
            if edge_res.rendered_section:
                parts.append(edge_res.rendered_section)
            full_txt = BLOCK_SEPARATOR.join(parts)
            return full_txt, self._block_tok.count_rendered(full_txt), edge_res

        full_txt, toks, edge_res = _compose(state)
        # Strict budget guard: evict lowest-utility non-anchor block if actual BPE exceeded budget
        while toks > token_budget and len(state) > 1:
            victim = min(
                state.keys(),
                key=lambda s: (evaluator.node_utility(s, state[s]), s),
            )
            del state[victim]
            full_txt, toks, edge_res = _compose(state)
        return full_txt, toks, edge_res

    def _finalize_result(
        self,
        *,
        graph: CodeGraph,
        intel: ADCOv121IntelligenceResult,
        task_text: str,
        task_kind: TaskKind,
        token_budget: int,
        rendered_text: str,
        total_tokens: int,
        state: dict[str, ContextTier],
        edge_res: EdgeRenderResult,
        test_pol: TestPolicyDecision,
        stopping_reason: str,
        ident_cov: float,
        match_cov: float,
        obj_val: float,
        t_intel: float,
        t_sel: float,
        t_total: float,
        marginal_trace: tuple[float, ...],
    ) -> ADCOv13Result:
        files: list[str] = []
        test_files: list[str] = []
        symbols: list[str] = []
        block_toks = 0
        test_blocks = 0
        test_toks = 0

        for sid, tier in sorted(state.items()):
            if tier == ContextTier.EXCLUDED:
                continue
            bt = self._block_tok.raw_block_tokens(graph, sid, tier)
            block_toks += bt
            sym = graph.get_symbol(sid)
            if sym is None:
                continue
            sf = graph.get_source_file(sym.file_id)
            rel = sf.relative_path if sf is not None else sym.file_id
            if rel not in files:
                files.append(rel)
            qname = sym.qualified_name or sym.name
            skey = f"{rel}::{qname}"
            if skey not in symbols:
                symbols.append(skey)
            if is_test_symbol(graph, sid):
                test_blocks += 1
                test_toks += bt
                if rel not in test_files:
                    test_files.append(rel)

        return ADCOv13Result(
            config=self._config,
            task_text=task_text,
            task_kind=task_kind,
            token_budget=token_budget,
            rendered_text=rendered_text,
            total_tokens=total_tokens,
            block_tokens=block_toks,
            edge_result=edge_res,
            test_policy=test_pol,
            selected_state=dict(state),
            selected_files=tuple(files),
            selected_symbols=tuple(symbols),
            test_files_selected=tuple(test_files),
            test_blocks_count=test_blocks,
            test_tokens_count=test_toks,
            stopping_reason=stopping_reason,
            ident_coverage=ident_cov,
            matchable_coverage=match_cov,
            objective_value=obj_val,
            budget_utilization_pct=(total_tokens / max(1, token_budget)) * 100.0,
            intelligence_seconds=t_intel,
            selection_seconds=t_sel,
            total_seconds=t_total,
            marginal_gain_trace=marginal_trace,
        )
