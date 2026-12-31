"""RQ-C: Precision-aware early stopping policies for ADCO v1.3."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from graphlox.adco_v121.intelligence import ADCOv121IntelligenceResult
from graphlox.adco_v121.models import SymbolRole
from graphlox.adco_v121.objective import ADCOv121ObjectiveEvaluator, compute_completeness_metrics
from graphlox.adco_v13.config import ADCOv13Config, StoppingStrategy
from graphlox.intelligence.requirements import RequirementKind
from graphlox.models import ContextTier

_IDENT_REQ_KINDS = frozenset(
    {
        RequirementKind.EXPLICIT_CONSTRAINT,
        RequirementKind.FILE_PATH,
        RequirementKind.STACK_FRAME,
        RequirementKind.CODE_IDENTIFIER,
    }
)


@dataclass(frozen=True, slots=True)
class StoppingDecision:
    """Explicit early-stopping check result."""

    should_stop: bool
    reason: str
    ident_coverage: float


def compute_identifier_coverage(
    intel: ADCOv121IntelligenceResult,
    evaluator: ADCOv121ObjectiveEvaluator,
    req_best: Mapping[str, float],
) -> float:
    """Compute weighted coverage strictly over identifier/file/stack requirements (excluding prose)."""
    ident_reqs = [
        r
        for r in intel.base_intelligence.requirement_set.matchable_requirements
        if r.kind in _IDENT_REQ_KINDS
    ]
    if not ident_reqs:
        return evaluator.matchable_coverage_from_best(req_best)
    w_sum = sum(r.weight for r in ident_reqs)
    if w_sum <= 0.0:
        return 0.0
    cov = sum(r.weight * req_best.get(r.req_id, 0.0) for r in ident_reqs)
    return cov / w_sum


def check_pre_step_stopping(
    *,
    state: Mapping[str, ContextTier],
    t3_nodes: set[str],
    intel: ADCOv121IntelligenceResult,
    evaluator: ADCOv121ObjectiveEvaluator,
    req_best: Mapping[str, float],
    config: ADCOv13Config,
) -> StoppingDecision:
    """Evaluate coverage-based stopping before selecting the next greedy bundle."""
    ident_cov = compute_identifier_coverage(intel, evaluator, req_best)
    strategy = config.stopping_strategy
    if strategy in (StoppingStrategy.V121_BUDGET_FILL, StoppingStrategy.MARGINAL_GAIN_FLOOR):
        return StoppingDecision(False, "", ident_cov)

    # Guard: never stop before at least 1 primary callable or type is at Tier 3
    has_primary_t3 = any(
        intel.symbol_roles.get(sid) in (SymbolRole.CALLABLE, SymbolRole.TYPE)
        for sid in t3_nodes
    )
    if not has_primary_t3:
        return StoppingDecision(False, "", ident_cov)

    if len(state) < config.min_blocks_before_stop:
        return StoppingDecision(False, "", ident_cov)

    if ident_cov >= config.ident_coverage_target:
        comp = compute_completeness_metrics(state, intel.mandatory_deps_map)
        if comp.dependency_tier2_complete:
            reason = (
                "coverage_sufficiency_v13"
                if strategy == StoppingStrategy.COVERAGE_AWARE
                else "combined_precision_coverage_stop"
            )
            return StoppingDecision(True, reason, ident_cov)

    return StoppingDecision(False, "", ident_cov)


def check_candidate_stopping(
    *,
    state: Mapping[str, ContextTier],
    t3_nodes: set[str],
    best_df: float,
    best_dc: int,
    best_adds_new_file_or_req: bool,
    intel: ADCOv121IntelligenceResult,
    config: ADCOv13Config,
) -> StoppingDecision:
    """Evaluate marginal-gain / redundancy stopping on the best feasible next bundle."""
    strategy = config.stopping_strategy
    if strategy in (StoppingStrategy.V121_BUDGET_FILL, StoppingStrategy.COVERAGE_AWARE):
        return StoppingDecision(False, "", 0.0)

    # Guard: never stop before at least 1 primary callable or type is at Tier 3
    has_primary_t3 = any(
        intel.symbol_roles.get(sid) in (SymbolRole.CALLABLE, SymbolRole.TYPE)
        for sid in t3_nodes
    )
    if not has_primary_t3 or len(state) < config.min_blocks_before_stop:
        return StoppingDecision(False, "", 0.0)

    density = best_df / max(1, best_dc)

    if strategy == StoppingStrategy.MARGINAL_GAIN_FLOOR:
        if density < config.min_marginal_density or best_df < config.min_marginal_gain:
            return StoppingDecision(True, "marginal_gain_floor_v13", 0.0)
        return StoppingDecision(False, "", 0.0)

    if strategy == StoppingStrategy.COMBINED_PRECISION:
        if density < config.min_marginal_density or best_df < config.min_marginal_gain:
            return StoppingDecision(True, "combined_precision_marginal_stop", 0.0)
        if not best_adds_new_file_or_req and density < config.redundancy_density_floor:
            return StoppingDecision(True, "combined_precision_redundancy_stop", 0.0)

    return StoppingDecision(False, "", 0.0)
