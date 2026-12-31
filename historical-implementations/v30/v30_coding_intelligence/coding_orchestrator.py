"""Steps 1-6: Multi-Step Coding Workflow Orchestrator (`coding_orchestrator.py`).

Clean, single-agent, explicit state-machine orchestrator connecting:
  Step 1: IssueAnalyzer
  Step 2: RepositoryExplorer (GraphLox v2.9 + symbol/line tools)
  Step 3: ImplementationPlanner (plan + auto-fetch complete target symbol bodies)
  Step 4: Verbatim SEARCH/REPLACE Implementation (`compile_search_replace_to_diff_v29`)
  Step 5: ValidationEngine (git apply + AST syntax + existing base-repo tests ONLY)
  Step 6: RevisionController (grounded disk-anchor + traceback revision, bounded retries)
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.product.v29_debug import (
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
)
from graphlox.product.v30_coding_intelligence.implementation_planner import ImplementationPlanner
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalyzer
from graphlox.product.v30_coding_intelligence.repository_explorer import RepositoryExplorer
from graphlox.product.v30_coding_intelligence.revision_controller import RevisionController
from graphlox.product.v30_coding_intelligence.validation_engine import ValidationEngine
from graphlox.product.v30_coding_intelligence.workflow_state import AttemptRecord, WorkflowStage, WorkflowState

V30_VERSION = "3.0.0-ci-rc1"

_IMPLEMENT_SYSTEM = (
    "You are a senior Python software engineer implementing a minimal, surgical bug fix. "
    "Use ONLY the provided issue analysis, implementation plan, and verbatim source code. "
    "Preserve existing public APIs and make minimal changes (support multi-file edits when needed). "
    "Output ONE OR MORE exact edit blocks using this EXACT format:\n"
    "FILE: relative/path/to/file.py\n"
    "<<<SEARCH\n"
    "<exact verbatim lines copied from SOURCE without the `123 | ` line number prefix>\n"
    "===\n"
    "<replacement lines with exact indentation>\n"
    ">>>END\n"
    "Every SEARCH block must match the file verbatim and uniquely (include 3-6 surrounding lines). "
    "Do NOT output unified diffs or line-number prefixes."
)


@dataclass(frozen=True, slots=True)
class OrchestratorConfig:
    exploration_token_budget: int = 2400
    plan_expansion_budget: int = 800
    max_revisions: int = 2
    implement_max_tokens: int = 1024
    run_existing_docker_tests: bool = True
    docker_timeout_s: int = 180


class CodingOrchestrator:
    """Explicit state-machine orchestrator for GraphLox v3.0 multi-step coding workflow."""

    def __init__(self, config: OrchestratorConfig | None = None) -> None:
        self._cfg = config or OrchestratorConfig()
        self._analyzer = IssueAnalyzer()
        self._planner = ImplementationPlanner()
        self._validator = ValidationEngine()
        self._revisor = RevisionController()

    def run(
        self,
        *,
        task_id: str,
        repository_id: str,
        snapshot_path: Path | str,
        issue_description: str,
        llm_call: Callable[[str, str, int], dict[str, Any]],
        state_dir: Path | str | None = None,
        docker_image: str | None = None,
        base_test_command: str | None = None,
    ) -> WorkflowState:
        t0_all = time.perf_counter()
        state = WorkflowState(task_id=task_id, repository_id=repository_id)
        snap = Path(snapshot_path).resolve()

        # STEP 1: Issue Understanding
        state.transition(WorkflowStage.ISSUE_ANALYSIS)
        analysis, u1 = self._analyzer.analyze(issue_description, llm_call=llm_call)
        state.record_llm_usage(u1["prompt_tokens"], u1["completion_tokens"], u1["wall_s"])
        state.issue_analysis = analysis.to_dict()

        # STEP 2: Repository Exploration
        state.transition(WorkflowStage.REPOSITORY_EXPLORATION)
        explorer = RepositoryExplorer(snap, state_dir=state_dir, reuse_shared_lexical_if_present=True)
        bundle = explorer.explore(
            issue_description,
            analysis,
            token_budget=self._cfg.exploration_token_budget,
        )
        state.retrieval_calls = bundle.retrieval_calls
        state.exploration = bundle.to_dict()

        # STEP 3: Implementation Planning (with source verification & exact target symbol fetch!)
        state.transition(WorkflowStage.IMPLEMENTATION_PLANNING)
        plan, enriched_context, u3 = self._planner.plan(
            issue_description=issue_description,
            analysis=analysis,
            bundle=bundle,
            explorer=explorer,
            llm_call=llm_call,
            extra_expansion_budget=self._cfg.plan_expansion_budget,
        )
        state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
        state.plan = plan.to_dict()

        plan_summary = (
            f"Root cause: {plan.root_cause}\n"
            f"Target files: {', '.join(plan.verified_existing_files or plan.files_to_modify)}\n"
            f"Target symbols: {', '.join(plan.symbols_to_modify)}\n"
            f"Changes: {'; '.join(plan.proposed_changes)}"
        )

        # STEP 4 + STEP 5 + STEP 6 (Bounded Implementation -> Validation -> Grounded Revision loop)
        current_prompt = (
            f"## Issue Analysis\n"
            f"- Bug: {analysis.bug_summary}\n"
            f"- Current: {analysis.current_behavior}\n"
            f"- Expected: {analysis.expected_behavior}\n\n"
            f"## Verified Implementation Plan\n{plan_summary}\n\n"
            f"## Retrieved Verbatim Repository Source\n{enriched_context}\n\n"
            "## Instructions\n"
            "Output exact `FILE:` / `<<<SEARCH` / `===` / `>>>END` edit block(s) implementing the plan. "
            "Copy SEARCH lines 100% verbatim from the source above (NO `123 | ` line-number prefixes)."
        )

        best_rank = (-1, -1, -1, -1)  # (existing_passed, syntax_ok, applied, compile_ok)

        for attempt_idx in range(0, self._cfg.max_revisions + 1):
            stage = WorkflowStage.IMPLEMENTATION if attempt_idx == 0 else WorkflowStage.FAILURE_ANALYSIS_REVISION
            state.transition(stage)

            gen = llm_call(_IMPLEMENT_SYSTEM, current_prompt, self._cfg.implement_max_tokens)
            state.record_llm_usage(
                gen.get("prompt_tokens", 0), gen.get("completion_tokens", 0), gen.get("wall_s", 0.0)
            )
            raw = gen.get("raw_response", "") if gen.get("ok") else ""
            errs: list[str] = []
            edits = []
            patch_text: str | None = None
            compile_ok = False
            patch_valid = False
            patch_applied = False
            syntax_ok = False
            ex_exec = False
            ex_pass = False
            test_tail = ""

            if not gen.get("ok"):
                errs.append(f"LLM generation error: {gen.get('error', 'unknown')}")
            else:
                rep_flag, rep_reason = detect_repetition_or_truncation(raw)
                if rep_flag and rep_reason:
                    errs.append(rep_reason)
                edits = extract_search_replace_blocks_v29(raw)
                comp = compile_search_replace_to_diff_v29(snap, edits)
                compile_ok = comp.ok
                if not comp.ok:
                    errs.extend(comp.errors)
                elif comp.unified_diff:
                    patch_text = comp.unified_diff
                    # STEP 5: Pre-Official Validation (NO held-out test_patch!)
                    state.transition(WorkflowStage.VALIDATION)
                    val = self._validator.validate(
                        snapshot_path=snap,
                        patch_text=patch_text,
                        repo_id=repository_id,
                        docker_image=docker_image,
                        base_test_command=base_test_command,
                        run_existing_docker_tests=self._cfg.run_existing_docker_tests,
                        timeout_s=self._cfg.docker_timeout_s,
                    )
                    patch_valid = val.patch_valid
                    patch_applied = val.patch_applied
                    syntax_ok = val.syntax_ok
                    ex_exec = val.existing_tests_executed
                    ex_pass = val.existing_tests_passed
                    test_tail = val.test_output_tail
                    errs.extend(val.errors)

            rec = AttemptRecord(
                attempt_index=attempt_idx,
                stage=stage.value,
                raw_response=raw,
                compile_ok=compile_ok,
                patch_valid=patch_valid,
                patch_applied=patch_applied,
                syntax_ok=syntax_ok,
                existing_tests_executed=ex_exec,
                existing_tests_passed=ex_pass,
                patch_text=patch_text,
                errors=errs,
                test_output_tail=test_tail,
                prompt_tokens=gen.get("prompt_tokens", 0),
                completion_tokens=gen.get("completion_tokens", 0),
                wall_s=gen.get("wall_s", 0.0),
            )
            state.attempts.append(rec)

            rank = (int(ex_pass), int(syntax_ok), int(patch_applied), int(compile_ok))
            if patch_applied and patch_text and rank > best_rank:
                best_rank = rank
                state.best_patch = patch_text
                state.best_attempt_index = attempt_idx

            # Success exit condition for pre-official validation: applied + syntax_ok + (no docker tests configured OR existing tests passed!)
            if patch_applied and syntax_ok and (not ex_exec or ex_pass):
                state.transition(WorkflowStage.FINAL_READY)
                state.termination_reason = (
                    f"pre_official_validation_passed_at_attempt_{attempt_idx}"
                )
                break

            if attempt_idx < self._cfg.max_revisions:
                current_prompt, extra_ctx = self._revisor.build_revision_prompt(
                    issue_description=issue_description,
                    plan_summary=plan_summary,
                    previous_response=raw,
                    failure_errors=errs,
                    failed_edits=edits,
                    test_output_tail=test_tail,
                    explorer=explorer,
                    base_context=enriched_context,
                )
                rec.revision_context_added = extra_ctx
        else:
            if state.best_patch is not None:
                state.transition(WorkflowStage.FINAL_READY)
                state.termination_reason = "bounded_revisions_exhausted_with_best_applied_patch"
            else:
                state.transition(WorkflowStage.FAILED)
                state.termination_reason = "bounded_revisions_exhausted_no_applicable_patch"

        state.total_wall_s = round(time.perf_counter() - t0_all, 2)
        return state
