"""GraphLox v3.1 — Model Context Ordering & Multi-File Reasoning Experimental Candidate.

STRICT ISOLATION:
- Isolated under `src/graphlox/product/v31_context_investigation/`.
- Never modifies frozen ADCO v1.1/v1.2.1, Spec 37, v2.6, v2.7, v2.8, v28-CR, v2.9, or v3.0.
- Supports cleanly toggled experimental arms (`enable_5tier_ordering`, `enable_multifile_reasoning`,
  `preserve_primary_budget`) so every factor is measured independently against Frozen v3.0.
"""

from graphlox.product.v31_context_investigation.context_organizer import (
    ContextTierBundle,
    FiveTierContextOrganizer,
)
from graphlox.product.v31_context_investigation.multifile_planner import (
    MultiFilePlan,
    MultiFilePlanner,
)
from graphlox.product.v31_context_investigation.v31_orchestrator import (
    V31_VERSION,
    V31CodingOrchestrator,
    V31OrchestratorConfig,
)

__all__ = [
    "V31_VERSION",
    "ContextTierBundle",
    "FiveTierContextOrganizer",
    "MultiFilePlan",
    "MultiFilePlanner",
    "V31CodingOrchestrator",
    "V31OrchestratorConfig",
]
