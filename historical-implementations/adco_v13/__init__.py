"""ADCO v1.3 — Context Efficiency Research Package (isolated from frozen v1.1 and v1.2.1)."""

from graphlox.adco_v13.agent_accounting import (
    AgentTrajectoryLedger,
    ComparisonProtocol,
    FailureClass,
    OraclePilotSpec,
    TurnUsageRecord,
)
from graphlox.adco_v13.config import (
    ADCOv13Config,
    EdgeRenderingStrategy,
    StoppingStrategy,
    TestSelectionStrategy,
    make_ablation_presets,
)
from graphlox.adco_v13.edge_renderer import EdgeRenderResult, render_dependency_edges_v13
from graphlox.adco_v13.engine import ADCOv13Engine, ADCOv13Result
from graphlox.adco_v13.stopping_policy import (
    StoppingDecision,
    check_candidate_stopping,
    check_pre_step_stopping,
    compute_identifier_coverage,
)
from graphlox.adco_v13.test_selector import (
    TestPolicyDecision,
    evaluate_test_selection_policy,
    is_test_symbol,
    prompt_has_explicit_test_intent,
)

__all__ = [
    "ADCOv13Config",
    "ADCOv13Engine",
    "ADCOv13Result",
    "AgentTrajectoryLedger",
    "ComparisonProtocol",
    "EdgeRenderResult",
    "EdgeRenderingStrategy",
    "FailureClass",
    "OraclePilotSpec",
    "StoppingDecision",
    "StoppingStrategy",
    "TestPolicyDecision",
    "TestSelectionStrategy",
    "TurnUsageRecord",
    "check_candidate_stopping",
    "check_pre_step_stopping",
    "compute_identifier_coverage",
    "evaluate_test_selection_policy",
    "is_test_symbol",
    "make_ablation_presets",
    "prompt_has_explicit_test_intent",
    "render_dependency_edges_v13",
]
