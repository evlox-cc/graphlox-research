"""Explicit Workflow State Machine & Reproducible Telemetry for GraphLox v3.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class WorkflowStage(StrEnum):
    INIT = "INIT"
    ISSUE_ANALYSIS = "ISSUE_ANALYSIS"
    REPOSITORY_EXPLORATION = "REPOSITORY_EXPLORATION"
    IMPLEMENTATION_PLANNING = "IMPLEMENTATION_PLANNING"
    IMPLEMENTATION = "IMPLEMENTATION"
    VALIDATION = "VALIDATION"
    FAILURE_ANALYSIS_REVISION = "FAILURE_ANALYSIS_REVISION"
    FINAL_READY = "FINAL_READY"
    FAILED = "FAILED"


@dataclass
class AttemptRecord:
    attempt_index: int  # 0 = initial implementation, 1..N = revisions
    stage: str
    raw_response: str
    compile_ok: bool
    patch_valid: bool
    patch_applied: bool
    syntax_ok: bool
    existing_tests_executed: bool
    existing_tests_passed: bool
    patch_text: str | None
    errors: list[str] = field(default_factory=list)
    test_output_tail: str = ""
    revision_context_added: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    wall_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_index": self.attempt_index,
            "stage": self.stage,
            "compile_ok": self.compile_ok,
            "patch_valid": self.patch_valid,
            "patch_applied": self.patch_applied,
            "syntax_ok": self.syntax_ok,
            "existing_tests_executed": self.existing_tests_executed,
            "existing_tests_passed": self.existing_tests_passed,
            "errors": list(self.errors),
            "test_output_tail": self.test_output_tail[-1200:],
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "wall_s": round(self.wall_s, 2),
            "raw_response": self.raw_response,
            "patch_text": self.patch_text,
        }


@dataclass
class WorkflowState:
    task_id: str
    repository_id: str
    stage: WorkflowStage = WorkflowStage.INIT
    stage_history: list[str] = field(default_factory=list)
    model_calls: int = 0
    retrieval_calls: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_wall_s: float = 0.0
    issue_analysis: dict[str, Any] = field(default_factory=dict)
    exploration: dict[str, Any] = field(default_factory=dict)
    plan: dict[str, Any] = field(default_factory=dict)
    attempts: list[AttemptRecord] = field(default_factory=list)
    best_patch: str | None = None
    best_attempt_index: int | None = None
    termination_reason: str = ""

    def transition(self, next_stage: WorkflowStage) -> None:
        self.stage = next_stage
        self.stage_history.append(next_stage.value)

    def record_llm_usage(self, prompt_tokens: int, completion_tokens: int, wall_s: float) -> None:
        self.model_calls += 1
        self.total_prompt_tokens += int(prompt_tokens or 0)
        self.total_completion_tokens += int(completion_tokens or 0)
        self.total_wall_s = round(self.total_wall_s + float(wall_s or 0.0), 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "repository_id": self.repository_id,
            "final_stage": self.stage.value,
            "stage_history": list(self.stage_history),
            "model_calls": self.model_calls,
            "retrieval_calls": self.retrieval_calls,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_wall_s": round(self.total_wall_s, 2),
            "issue_analysis": self.issue_analysis,
            "exploration": self.exploration,
            "plan": self.plan,
            "attempts": [a.to_dict() for a in self.attempts],
            "best_patch": self.best_patch,
            "best_attempt_index": self.best_attempt_index,
            "termination_reason": self.termination_reason,
        }
