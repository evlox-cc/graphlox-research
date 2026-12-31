"""Independent configuration and V0–V7 ablation presets for ADCO v1.3.

Strictly separated from frozen ADCO v1.1 and ADCO v1.2.1 configurations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from graphlox.adco_v121.models import ADCOv121Config


class EdgeRenderingStrategy(StrEnum):
    """RQ-A: Dependency-edge rendering and selection strategies."""

    VERBOSE_V121 = "verbose_v121"  # Variant A: reference v1.2.1 verbose edge lines
    COMPACT_QNAME = "compact_qname"  # Variant B: compact qualified-name lines (100% edges)
    GROUPED_ADJACENCY = "grouped_adjacency"  # Variant C: grouped by (src, rel_type) (100% edges)
    TOP_K_COMPACT = "top_k_compact"  # Variant D: relevance-ranked top-K edges (selection policy)


class TestSelectionStrategy(StrEnum):
    """RQ-B: Task-aware test-file selection strategies."""

    V121_DEFAULT = "v121_default"  # Strategy A: unmodified v1.2.1 behaviour
    TASK_INTENT_FILTER = "task_intent_filter"  # Strategy B: exclude non-explicit tests unless TEST task
    RELEVANCE_GATED = "relevance_gated"  # Strategy C: gate tests by direct lexical/req relevance
    CONDITIONAL_UTILITY = "conditional_utility"  # Strategy D: down-weight tests + cap test budget share


class StoppingStrategy(StrEnum):
    """RQ-C: Precision-aware early stopping strategies."""

    V121_BUDGET_FILL = "v121_budget_fill"  # Strategy A: reference v1.2.1 budget filling
    MARGINAL_GAIN_FLOOR = "marginal_gain_floor"  # Strategy B: stop on low dF/dc or dF
    COVERAGE_AWARE = "coverage_aware"  # Strategy C: stop on identifier-requirement coverage sufficiency
    COMBINED_PRECISION = "combined_precision"  # Strategy D: combined coverage + marginal-gain + redundancy


@dataclass(frozen=True, slots=True)
class ADCOv13Config:
    """Explicit, serializable experimental configuration for ADCO v1.3."""

    variant_id: str = "custom"
    edge_strategy: EdgeRenderingStrategy = EdgeRenderingStrategy.VERBOSE_V121
    test_strategy: TestSelectionStrategy = TestSelectionStrategy.V121_DEFAULT
    stopping_strategy: StoppingStrategy = StoppingStrategy.V121_BUDGET_FILL

    # RQ-A parameters
    edge_top_k: int = 12

    # RQ-B parameters
    test_relevance_threshold: float = 0.45
    test_downweight_factor: float = 0.15
    max_test_budget_share: float = 0.15

    # RQ-C parameters
    min_marginal_density: float = 0.0020
    min_marginal_gain: float = 0.05
    ident_coverage_target: float = 0.75
    min_blocks_before_stop: int = 4
    redundancy_density_floor: float = 0.0035

    # Base ADCO v1.2.1 parameters (frozen defaults reused read-only)
    base_v121_config: ADCOv121Config = field(default_factory=ADCOv121Config)
    use_fast_engine: bool = True

    def is_v0_reference(self) -> bool:
        return (
            self.edge_strategy == EdgeRenderingStrategy.VERBOSE_V121
            and self.test_strategy == TestSelectionStrategy.V121_DEFAULT
            and self.stopping_strategy == StoppingStrategy.V121_BUDGET_FILL
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm_version": "adco_v1_3",
            "variant_id": self.variant_id,
            "edge_strategy": self.edge_strategy.value,
            "test_strategy": self.test_strategy.value,
            "stopping_strategy": self.stopping_strategy.value,
            "edge_top_k": self.edge_top_k,
            "test_relevance_threshold": self.test_relevance_threshold,
            "test_downweight_factor": self.test_downweight_factor,
            "max_test_budget_share": self.max_test_budget_share,
            "min_marginal_density": self.min_marginal_density,
            "min_marginal_gain": self.min_marginal_gain,
            "ident_coverage_target": self.ident_coverage_target,
            "min_blocks_before_stop": self.min_blocks_before_stop,
            "redundancy_density_floor": self.redundancy_density_floor,
            "use_fast_engine": self.use_fast_engine,
            "base_v121_config": self.base_v121_config.to_dict(),
        }


def make_ablation_presets() -> dict[str, ADCOv13Config]:
    """Return the exact V0–V7 independent & combined ablation configurations."""
    compact = EdgeRenderingStrategy.GROUPED_ADJACENCY
    tests = TestSelectionStrategy.TASK_INTENT_FILTER
    stop = StoppingStrategy.COMBINED_PRECISION
    return {
        "V0": ADCOv13Config(variant_id="V0"),
        "V1": ADCOv13Config(variant_id="V1", edge_strategy=compact),
        "V2": ADCOv13Config(variant_id="V2", test_strategy=tests),
        "V3": ADCOv13Config(variant_id="V3", stopping_strategy=stop),
        "V4": ADCOv13Config(variant_id="V4", edge_strategy=compact, test_strategy=tests),
        "V5": ADCOv13Config(variant_id="V5", edge_strategy=compact, stopping_strategy=stop),
        "V6": ADCOv13Config(variant_id="V6", test_strategy=tests, stopping_strategy=stop),
        "V7": ADCOv13Config(
            variant_id="V7", edge_strategy=compact, test_strategy=tests, stopping_strategy=stop
        ),
    }
