"""RQ-D & RQ-E: Cumulative multi-turn agent token-accounting & oracle-context pilot harness.

Prepared for Steps 11–12 without executing any live LLM/API calls until explicit approval.
Clearly distinguishes provider-reported tokens from tokenizer-estimated tokens, tracks
cached input tokens separately (never silently excluded), and implements the 11-class
failure taxonomy required for separating retrieval failures from model/harness failures.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any


class FailureClass(StrEnum):
    """11-class failure taxonomy separating retrieval vs model vs harness failures."""

    RETRIEVAL_FAILURE = "retrieval_failure"
    MISSING_RELEVANT_FILE = "missing_relevant_file"
    MISSING_RELEVANT_SYMBOL = "missing_relevant_symbol"
    MISSING_DEPENDENCY_CONTEXT = "missing_dependency_context"
    MODEL_REASONING_FAILURE = "model_reasoning_failure"
    PATCH_GENERATION_FAILURE = "patch_generation_failure"
    PATCH_APPLICATION_FAILURE = "patch_application_failure"
    TEST_FAILURE = "test_failure"
    TIMEOUT = "timeout"
    ENVIRONMENT_FAILURE = "environment_failure"
    UNCLEAR_TASK_SPECIFICATION = "unclear_task_specification"


class ComparisonProtocol(StrEnum):
    """Two required RQ-D agent accounting comparison protocols."""

    EQUAL_INITIAL_BUDGET = "equal_initial_budget"
    NATURAL_EXPLORATION = "natural_exploration"


@dataclass(frozen=True, slots=True)
class TurnUsageRecord:
    """Exact per-turn model request/response token and tool accounting."""

    turn_index: int
    provider_input_tokens: int | None
    provider_output_tokens: int | None
    provider_cached_input_tokens: int | None
    estimated_input_tokens: int
    estimated_output_tokens: int
    tokenizer_id: str
    tool_calls_count: int = 0
    tool_result_tokens_estimated: int = 0
    graphlox_context_tokens_estimated: int = 0
    baseline_context_tokens_estimated: int = 0
    latency_seconds: float = 0.0

    @property
    def authoritative_input_tokens(self) -> int:
        return (
            self.provider_input_tokens
            if self.provider_input_tokens is not None
            else self.estimated_input_tokens
        )

    @property
    def authoritative_output_tokens(self) -> int:
        return (
            self.provider_output_tokens
            if self.provider_output_tokens is not None
            else self.estimated_output_tokens
        )


@dataclass
class AgentTrajectoryLedger:
    """Cumulative task-level token, cost, tool-call, and outcome ledger across all turns."""

    run_id: str
    task_id: str
    system_arm: str  # e.g. conventional_exploration, bm25, adco_v121, adco_v13_V7
    protocol: ComparisonProtocol
    model_id: str
    turns: list[TurnUsageRecord] = field(default_factory=list)
    task_succeeded: bool = False
    failure_classes: list[FailureClass] = field(default_factory=list)
    input_price_per_1m_usd: float | None = None
    output_price_per_1m_usd: float | None = None

    def add_turn(self, turn: TurnUsageRecord) -> None:
        self.turns.append(turn)

    @property
    def cumulative_input_tokens(self) -> int:
        return sum(t.authoritative_input_tokens for t in self.turns)

    @property
    def cumulative_output_tokens(self) -> int:
        return sum(t.authoritative_output_tokens for t in self.turns)

    @property
    def cumulative_cached_input_tokens(self) -> int:
        return sum(t.provider_cached_input_tokens or 0 for t in self.turns)

    @property
    def total_tokens(self) -> int:
        return self.cumulative_input_tokens + self.cumulative_output_tokens

    @property
    def total_tool_calls(self) -> int:
        return sum(t.tool_calls_count for t in self.turns)

    @property
    def total_latency_seconds(self) -> float:
        return sum(t.latency_seconds for t in self.turns)

    @property
    def uses_provider_counts(self) -> bool:
        return bool(self.turns) and all(t.provider_input_tokens is not None for t in self.turns)

    @property
    def estimated_cost_usd(self) -> float | None:
        if self.input_price_per_1m_usd is None or self.output_price_per_1m_usd is None:
            return None
        return (
            (self.cumulative_input_tokens / 1_000_000.0) * self.input_price_per_1m_usd
            + (self.cumulative_output_tokens / 1_000_000.0) * self.output_price_per_1m_usd
        )

    def summary_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "task_id": self.task_id,
            "system_arm": self.system_arm,
            "protocol": self.protocol.value,
            "model_id": self.model_id,
            "num_turns": len(self.turns),
            "uses_provider_counts": self.uses_provider_counts,
            "cumulative_input_tokens": self.cumulative_input_tokens,
            "cumulative_cached_input_tokens": self.cumulative_cached_input_tokens,
            "cumulative_output_tokens": self.cumulative_output_tokens,
            "total_tokens": self.total_tokens,
            "total_tool_calls": self.total_tool_calls,
            "total_latency_seconds": round(self.total_latency_seconds, 4),
            "estimated_cost_usd": round(self.estimated_cost_usd, 6)
            if self.estimated_cost_usd is not None
            else None,
            "task_succeeded": self.task_succeeded,
            "failure_classes": [fc.value for fc in self.failure_classes],
        }

    def save_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "summary": self.summary_dict(),
            "turns": [asdict(t) for t in self.turns],
        }
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


@dataclass(frozen=True, slots=True)
class OraclePilotSpec:
    """Pre-registered oracle-context pilot specification (RQ-E Phase A)."""

    pilot_id: str
    model_id: str
    repositories: tuple[str, ...] = ("django", "scikit-learn", "pytest")
    pilot_task_count: int = 10
    target_min_pass_rate: float = 0.35
    require_structured_edit_tool: bool = True
    require_isolated_test_runner: bool = True
    max_turns_per_task: int = 8
    timeout_seconds_per_task: int = 300

    def evaluate_pilot_readiness(self, ledgers: list[AgentTrajectoryLedger]) -> dict[str, Any]:
        n = len(ledgers)
        passed = sum(1 for lg in ledgers if lg.task_succeeded)
        rate = passed / n if n > 0 else 0.0
        return {
            "pilot_id": self.pilot_id,
            "model_id": self.model_id,
            "tasks_evaluated": n,
            "tasks_passed": passed,
            "pass_rate": round(rate, 4),
            "target_min_pass_rate": self.target_min_pass_rate,
            "harness_ready_for_main_experiment": rate >= self.target_min_pass_rate and n >= self.pilot_task_count,
            "avg_cumulative_input_tokens": round(
                sum(lg.cumulative_input_tokens for lg in ledgers) / n, 1
            )
            if n > 0
            else None,
            "tokens_per_solved_task": round(
                sum(lg.cumulative_input_tokens for lg in ledgers) / passed, 1
            )
            if passed > 0
            else None,
        }
