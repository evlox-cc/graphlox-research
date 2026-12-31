"""GraphLox v3.1 Experimental Orchestrator (`v31_orchestrator.py`).

Supports cleanly isolated ablation experiments against Frozen v3.0:
  - `enable_5tier_ordering=True, enable_multifile_reasoning=False`: Phase 4 pure context ordering.
  - `enable_5tier_ordering=False, enable_multifile_reasoning=True`: Phase 5 pure multi-file reasoning.
  - `enable_5tier_ordering=True, enable_multifile_reasoning=True`: Phase 6 combined configuration.

STRICT RESEARCH INTEGRITY:
- Reuses frozen `IssueAnalyzer`, `RepositoryExplorer`, `ValidationEngine`, `RevisionController`,
  `compile_search_replace_to_diff_v29`, and `WorkflowState` without modifying any frozen file.
- Pre-official validation runs ONLY base-repo tests; NEVER exposes held-out `test_patch`.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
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
from graphlox.product.v30_coding_intelligence.workflow_state import (
    AttemptRecord,
    WorkflowStage,
    WorkflowState,
)
from graphlox.product.v31_context_investigation.context_organizer import (
    FiveTierContextOrganizer,
    strip_line_number_prefixes,
)
from graphlox.product.v31_context_investigation.multifile_planner import MultiFilePlan, MultiFilePlanner

V31_VERSION = "3.1.0-ctx-exp1"

_V31_IMPLEMENT_SYSTEM = (
    "You are a senior Python software engineer implementing a minimal, complete bug fix. "
    "Read `[TIER 1] Complete Target Functions / Methods` FIRST — these are your primary edit targets. "
    "Use ONLY verbatim lines from the provided source code. Preserve existing public APIs. "
    "If the verified plan lists multiple affected files, emit an edit block for EVERY affected file.\n"
    "Output ONE OR MORE exact edit blocks using this EXACT format:\n"
    "FILE: relative/path/to/file.py\n"
    "<<<SEARCH\n"
    "<exact verbatim lines copied from the source (3-8 surrounding lines; NO line-number prefixes)>\n"
    "===\n"
    "<modified replacement lines (MUST differ from SEARCH — never emit a no-op edit!)>\n"
    ">>>END\n"
    "Keep each SEARCH block focused (5-20 lines around the change) so output is never truncated."
)


@dataclass(frozen=True, slots=True)
class V31OrchestratorConfig:
    exploration_token_budget: int = 2000
    plan_expansion_budget: int = 850
    max_revisions: int = 2
    implement_max_tokens: int = 1024
    run_existing_docker_tests: bool = True
    docker_timeout_s: int = 180
    enable_5tier_ordering: bool = True
    enable_multifile_reasoning: bool = False
    preserve_primary_budget: bool = True


class V31CodingOrchestrator:
    """Isolated v3.1 experimental coding workflow orchestrator."""

    def __init__(self, config: V31OrchestratorConfig | None = None) -> None:
        self._cfg = config or V31OrchestratorConfig()
        self._analyzer = IssueAnalyzer()
        self._v30_planner = ImplementationPlanner()
        self._mf_planner = MultiFilePlanner()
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

        # STEP 1: Issue Understanding (frozen IssueAnalyzer)
        state.transition(WorkflowStage.ISSUE_ANALYSIS)
        analysis, u1 = self._analyzer.analyze(issue_description, llm_call=llm_call)
        state.record_llm_usage(u1["prompt_tokens"], u1["completion_tokens"], u1["wall_s"])
        state.issue_analysis = analysis.to_dict()

        # STEP 2: Repository Exploration (anti-dilution optional via preserve_primary_budget)
        state.transition(WorkflowStage.REPOSITORY_EXPLORATION)
        explorer = RepositoryExplorer(snap, state_dir=state_dir, reuse_shared_lexical_if_present=True)
        organizer = FiveTierContextOrganizer(explorer)
        bundle = organizer.explore_without_dilution(
            issue_description,
            analysis,
            token_budget=self._cfg.exploration_token_budget,
            preserve_primary_budget=self._cfg.preserve_primary_budget,
        )
        state.retrieval_calls = bundle.retrieval_calls
        state.exploration = bundle.to_dict()

        # STEP 3: Planning (either v3.0 single-schema planner OR Phase 5 MultiFilePlanner)
        state.transition(WorkflowStage.IMPLEMENTATION_PLANNING)
        mf_plan: MultiFilePlan | None = None
        if self._cfg.enable_multifile_reasoning:
            mf_plan, u3 = self._mf_planner.plan(
                issue_description=issue_description,
                analysis=analysis,
                bundle=bundle,
                explorer=explorer,
                llm_call=llm_call,
            )
            state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
            target_files = list(mf_plan.verified_existing_files or mf_plan.files_to_modify)
            target_symbols = list(mf_plan.verified_symbols or mf_plan.symbols_to_modify)
            plan_summary = (
                f"Root cause: {mf_plan.root_cause}\n"
                f"Affected files ({len(target_files)}): {', '.join(target_files)}\n"
                f"Target symbols: {', '.join(target_symbols)}\n"
                f"Per-file changes:\n"
                + "\n".join(f"  - {c}" for c in mf_plan.proposed_changes)
                + (
                    "\nTargeted tests: " + ", ".join(mf_plan.targeted_tests)
                    if mf_plan.targeted_tests
                    else ""
                )
            )
            fallback_enriched = bundle.rendered_context
        else:
            v30_plan, fallback_enriched, u3 = self._v30_planner.plan(
                issue_description=issue_description,
                analysis=analysis,
                bundle=bundle,
                explorer=explorer,
                llm_call=llm_call,
                extra_expansion_budget=self._cfg.plan_expansion_budget,
            )
            state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
            target_files = list(v30_plan.verified_existing_files or v30_plan.files_to_modify)
            target_symbols = list(v30_plan.symbols_to_modify)
            state.plan = v30_plan.to_dict()
            plan_summary = (
                f"Root cause: {v30_plan.root_cause}\n"
                f"Target files: {', '.join(target_files)}\n"
                f"Target symbols: {', '.join(target_symbols)}\n"
                f"Changes: {'; '.join(v30_plan.proposed_changes)}"
            )

        # PHASE 4: 5-Tier Context Ordering vs v3.0 append ordering
        delivered_files: set[str] = set(bundle.selected_files)
        if self._cfg.enable_5tier_ordering:
            tier_bundle = organizer.organize_5tier_context(
                bundle=bundle,
                target_files=target_files,
                target_symbols=list(dict.fromkeys([*target_symbols, *analysis.mentioned_symbols[:4]])),
                total_budget=self._cfg.exploration_token_budget + self._cfg.plan_expansion_budget,
                strip_prefixes=True,
            )
            enriched_context = tier_bundle.rendered_context
            delivered_files = set(tier_bundle.selected_files)
            state.exploration["context_ordering_mode"] = "v31_5tier"
            state.exploration["tier_tokens"] = tier_bundle.tier_tokens
            state.exploration["tier_files"] = tier_bundle.tier_files
            if mf_plan is not None:
                mf_plan = replace(mf_plan, expanded_symbol_blocks_count=tier_bundle.target_symbol_count)
                state.plan = mf_plan.to_dict()
            else:
                state.plan["expanded_symbol_blocks_count"] = tier_bundle.target_symbol_count
        else:
            # Keep v3.0 append-style ordering (still expand planned symbols if mf_plan was used)
            enriched_context = fallback_enriched
            if mf_plan is not None:
                exp_blocks: list[str] = []
                for fp in target_files[:3]:
                    for sym in target_symbols[:4]:
                        blk = explorer.get_symbol_source(fp, sym, max_lines=95)
                        if blk and blk["rendered"] not in enriched_context and blk["rendered"] not in exp_blocks:
                            exp_blocks.append(blk["rendered"])
                if exp_blocks:
                    enriched_context = (
                        enriched_context
                        + "\n---\n## Exact Planned Target Symbol Bodies (Verbatim Disk Source)\n"
                        + "\n---\n".join(exp_blocks[:3])
                    )
                mf_plan = replace(mf_plan, expanded_symbol_blocks_count=len(exp_blocks[:3]))
                state.plan = mf_plan.to_dict()
            state.exploration["context_ordering_mode"] = "v30_append"

        # STEP 4 + STEP 5 + STEP 6 (Bounded Implementation -> Validation -> Completeness -> Revision)
        sys_prompt = _V31_IMPLEMENT_SYSTEM if self._cfg.enable_5tier_ordering else (
            "You are a senior Python software engineer implementing a minimal, complete bug fix. "
            "If the verified plan lists multiple affected files, emit an edit block for EVERY affected file.\n"
            "Output ONE OR MORE exact edit blocks:\n"
            "FILE: relative/path/to/file.py\n<<<SEARCH\n<exact verbatim lines>\n===\n<replacement lines>\n>>>END\n"
            "Never emit a no-op edit (SEARCH == REPLACE)."
        )

        current_prompt = (
            f"## Issue Analysis\n"
            f"- Bug: {analysis.bug_summary}\n"
            f"- Current: {analysis.current_behavior}\n"
            f"- Expected: {analysis.expected_behavior}\n\n"
            f"## Verified Implementation Plan\n{plan_summary}\n\n"
            f"## Retrieved Verbatim Repository Source\n{enriched_context}\n\n"
            "## Instructions\n"
            "Output exact `FILE:` / `<<<SEARCH` / `===` / `>>>END` edit block(s) implementing the plan. "
            "Make actual code changes (never copy SEARCH identically into REPLACE)."
        )

        best_rank = (-1, -1, -1, -1, -1)  # (ex_pass, complete, syntax_ok, applied, compile_ok)

        for attempt_idx in range(0, self._cfg.max_revisions + 1):
            stage = WorkflowStage.IMPLEMENTATION if attempt_idx == 0 else WorkflowStage.FAILURE_ANALYSIS_REVISION
            state.transition(stage)

            gen = llm_call(sys_prompt, current_prompt, self._cfg.implement_max_tokens)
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
            missing_planned_files: list[str] = []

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
                    # STEP 5: Pre-Official Validation (existing base tests ONLY!)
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

                    # Phase 5 Multi-file completeness check
                    if self._cfg.enable_multifile_reasoning and mf_plan is not None and patch_applied:
                        missing_planned_files = self._mf_planner.check_multifile_completeness(
                            plan=mf_plan,
                            patched_files=list(val.modified_files),
                            delivered_files=delivered_files,
                        )
                        if missing_planned_files:
                            errs.append(
                                f"Incomplete multi-file implementation: plan requires edits to {missing_planned_files}, "
                                f"but patch only modified {list(val.modified_files)}."
                            )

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

            is_complete = int(len(missing_planned_files) == 0)
            rank = (int(ex_pass), is_complete, int(syntax_ok), int(patch_applied), int(compile_ok))
            if patch_applied and patch_text and rank > best_rank:
                best_rank = rank
                state.best_patch = patch_text
                state.best_attempt_index = attempt_idx

            if patch_applied and syntax_ok and is_complete and (not ex_exec or ex_pass):
                state.transition(WorkflowStage.FINAL_READY)
                state.termination_reason = f"pre_official_validation_passed_at_attempt_{attempt_idx}"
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
                # Strip line-number prefixes in revision prompt when 5-tier clean verbatim mode is active
                if self._cfg.enable_5tier_ordering and extra_ctx:
                    clean_extra = "\n---\n".join(strip_line_number_prefixes(b) for b in extra_ctx.split("\n---\n"))
                    current_prompt = current_prompt.replace(extra_ctx, clean_extra)
                # If multi-file completeness flagged missing planned files, inject their Tier 1 source!
                if missing_planned_files:
                    mf_snips: list[str] = []
                    for mfp in missing_planned_files[:2]:
                        for sym in target_symbols[:4]:
                            t1, _ = organizer.extract_target_function_and_class_header(mfp, sym, max_fn_lines=85)
                            if t1:
                                mf_snips.append(t1)
                                break
                    if mf_snips:
                        current_prompt += (
                            "\n\n## Missing Planned File(s) Verbatim Source (Include Edit Blocks for ALL Affected Files)\n"
                            + "\n---\n".join(mf_snips)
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
