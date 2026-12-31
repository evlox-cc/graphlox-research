"""Isolated v3.2 Candidate Orchestrator (`v32_orchestrator.py`).

Composes frozen v3.0/v3.1 components (ZERO modifications to frozen prompts, IssueAnalyzer,
RepositoryExplorer, FiveTierContextOrganizer, MultiFilePlanner, ValidationEngine, or
RevisionController) with the four isolated v3.2 bottleneck corrections:
  1. `V32RetrievalRefiner` (RC-03, RC-04): refined retrieval inside Step 2 exploration.
  2. `filter_production_affected_files` + `should_enforce_multifile_completeness` (RC-05).
  3. `TestFileWritePolicy` (RC-02): safe test-file write guard before Step 5 validation.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v29_debug import (
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
)
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalyzer
from graphlox.product.v30_coding_intelligence.repository_explorer import (
    ExplorationBundle,
    RepositoryExplorer,
)
from graphlox.product.v30_coding_intelligence.revision_controller import RevisionController
from graphlox.product.v30_coding_intelligence.validation_engine import ValidationEngine
from graphlox.product.v30_coding_intelligence.workflow_state import (
    AttemptRecord,
    WorkflowStage,
    WorkflowState,
)
from graphlox.product.v31_context_investigation.context_organizer import (
    FiveTierContextOrganizer,
    classify_file_tier,
    strip_line_number_prefixes,
)
from graphlox.product.v31_context_investigation.multifile_planner import MultiFilePlanner
from graphlox.product.v31_context_investigation.v31_orchestrator import _V31_IMPLEMENT_SYSTEM
from graphlox.product.v32_bottleneck_corrections.patch_safety_policy import (
    TestFileWriteMode,
    TestFileWritePolicy,
)
from graphlox.product.v32_bottleneck_corrections.planning_fixes import (
    filter_production_affected_files,
    should_enforce_multifile_completeness,
)
from graphlox.product.v32_bottleneck_corrections.retrieval_fixes import (
    V32RetrievalConfig,
    V32RetrievalRefiner,
)


@dataclass(frozen=True, slots=True)
class V32OrchestratorConfig:
    exploration_token_budget: int = 3200
    plan_expansion_budget: int = 1200
    plan_max_tokens: int = 900
    max_revisions: int = 2
    implement_max_tokens: int = 1280
    run_existing_docker_tests: bool = True
    docker_timeout_s: int = 180
    test_file_write_mode: TestFileWriteMode = TestFileWriteMode.PRODUCTION_ONLY_REJECT
    retrieval_config: V32RetrievalConfig = V32RetrievalConfig()


class V32CandidateOrchestrator:
    """Thin isolated composition of frozen v3.1 workflow + v3.2 bottleneck corrections."""

    def __init__(self, config: V32OrchestratorConfig | None = None) -> None:
        self._cfg = config or V32OrchestratorConfig()
        self._analyzer = IssueAnalyzer()
        self._mf_planner = MultiFilePlanner()
        self._validator = ValidationEngine()
        self._revisor = RevisionController()
        self._policy = TestFileWritePolicy(self._cfg.test_file_write_mode)
        self._tok = TiktokenTokenizer()

    def _explore_v32(
        self,
        explorer: RepositoryExplorer,
        issue_description: str,
        analysis: Any,
        token_budget: int,
    ) -> ExplorationBundle:
        refiner = V32RetrievalRefiner(explorer.engine, config=self._cfg.retrieval_config)
        explorer.retrieval_calls += 1
        primary = refiner.retrieve_context(issue_description, token_budget=token_budget)
        prim_blocks: list[tuple[str, str, int]] = []
        # Preserve score order from packed blocks (NOT alphabetical selected_files!)
        selected_files: list[str] = []
        for blk in primary["rendered_context"].split("\n---\n"):
            if not blk.strip():
                continue
            first = blk.splitlines()[0]
            fp = first[len("FILE: ") :].split(" ")[0].strip() if first.startswith("FILE: ") else ""
            prim_blocks.append((fp, blk, classify_file_tier(fp)))
            if fp and fp not in selected_files:
                selected_files.append(fp)

        # Bounded secondary gap-filler (same anti-dilution contract as v3.1)
        follow_terms = " ".join(
            [*analysis.mentioned_files[:3], *analysis.mentioned_symbols[:5], *analysis.search_queries[:1]]
        ).strip()
        if follow_terms:
            explorer.retrieval_calls += 1
            secondary = refiner.retrieve_context(follow_terms, token_budget=min(900, token_budget))
            existing_fps = {fp for fp, _, _ in prim_blocks if fp}
            for blk in secondary["rendered_context"].split("\n---\n"):
                if not blk.strip():
                    continue
                first = blk.splitlines()[0]
                if not first.startswith("FILE: "):
                    continue
                bfp = first[len("FILE: ") :].split(" ")[0].strip()
                btier = classify_file_tier(bfp)
                if bfp in existing_fps or btier >= 5:
                    continue
                cur_toks = sum(self._tok.count_tokens(b) + 4 for _, b, _ in prim_blocks)
                btok = self._tok.count_tokens(blk) + 4
                while cur_toks + btok > token_budget:
                    t5_idx = next((i for i in range(len(prim_blocks) - 1, -1, -1) if prim_blocks[i][2] == 5), None)
                    if t5_idx is None:
                        break
                    removed_fp, removed_blk, _ = prim_blocks.pop(t5_idx)
                    cur_toks -= self._tok.count_tokens(removed_blk) + 4
                    if removed_fp in selected_files:
                        selected_files.remove(removed_fp)
                if cur_toks + btok <= token_budget:
                    prim_blocks.append((bfp, blk, btier))
                    existing_fps.add(bfp)
                    if bfp not in selected_files:
                        selected_files.append(bfp)

        prim_blocks.sort(key=lambda item: item[2])
        rendered = "\n---\n".join(b for _, b, _ in prim_blocks)
        rel_tests, rels = explorer.discover_related_tests_and_deps(selected_files)
        return ExplorationBundle(
            selected_files=selected_files,
            related_test_files=rel_tests,
            graph_relationships=rels,
            symbol_blocks=[],
            rendered_context=rendered,
            tokens_used=self._tok.count_tokens(rendered),
            retrieval_calls=explorer.retrieval_calls,
        )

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

        # STEP 1: Issue Analysis (frozen v3.0 IssueAnalyzer, zero prompt change!)
        state.transition(WorkflowStage.ISSUE_ANALYSIS)
        analysis, u1 = self._analyzer.analyze(issue_description, llm_call=llm_call)
        state.record_llm_usage(u1["prompt_tokens"], u1["completion_tokens"], u1["wall_s"])
        state.issue_analysis = analysis.to_dict()

        # STEP 2: Repository Exploration (isolated v3.2 retrieval refiner)
        state.transition(WorkflowStage.REPOSITORY_EXPLORATION)
        explorer = RepositoryExplorer(snap, state_dir=state_dir, reuse_shared_lexical_if_present=True)
        organizer = FiveTierContextOrganizer(explorer)
        bundle = self._explore_v32(
            explorer, issue_description, analysis, token_budget=self._cfg.exploration_token_budget
        )
        state.retrieval_calls = bundle.retrieval_calls
        state.exploration = bundle.to_dict()

        # STEP 3: Multi-File Planning (frozen MultiFilePlanner + RC-05 plan token headroom & prod filter!)
        state.transition(WorkflowStage.IMPLEMENTATION_PLANNING)

        def _plan_llm_call(sp: str, up: str, mt: int) -> dict[str, Any]:
            return llm_call(sp, up, max(mt, self._cfg.plan_max_tokens))

        mf_plan, u3 = self._mf_planner.plan(
            issue_description=issue_description,
            analysis=analysis,
            bundle=bundle,
            explorer=explorer,
            llm_call=_plan_llm_call,
        )
        state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
        prod_files, merged_tests = filter_production_affected_files(
            list(mf_plan.verified_existing_files or mf_plan.files_to_modify),
            list(mf_plan.targeted_tests),
        )
        mf_plan = replace(
            mf_plan,
            verified_existing_files=tuple(prod_files),
            targeted_tests=tuple(merged_tests),
        )
        target_symbols = list(mf_plan.verified_symbols or mf_plan.symbols_to_modify)

        # STEP 3B: Frozen v3.1 5-tier context organization (unchanged!)
        tier_bundle = organizer.organize_5tier_context(
            bundle=bundle,
            target_files=prod_files,
            target_symbols=list(dict.fromkeys([*target_symbols, *analysis.mentioned_symbols[:4]])),
            total_budget=self._cfg.exploration_token_budget + self._cfg.plan_expansion_budget,
            strip_prefixes=True,
        )
        enriched_context = tier_bundle.rendered_context
        delivered_files = set(tier_bundle.selected_files)
        state.exploration["context_ordering_mode"] = "v32_5tier"
        state.exploration["tier_tokens"] = tier_bundle.tier_tokens
        state.exploration["tier_files"] = tier_bundle.tier_files
        mf_plan = replace(mf_plan, expanded_symbol_blocks_count=tier_bundle.target_symbol_count)
        state.plan = mf_plan.to_dict()

        plan_summary = (
            f"Root cause: {mf_plan.root_cause}\n"
            f"Affected files ({len(prod_files)}): {', '.join(prod_files)}\n"
            f"Target symbols: {', '.join(target_symbols)}\n"
            f"Per-file changes:\n"
            + "\n".join(f"  - {c}" for c in mf_plan.proposed_changes)
            + ("\nTargeted tests: " + ", ".join(merged_tests) if merged_tests else "")
        )

        # Reuse exact frozen v3.1 system prompt (zero hidden prompt changes!)
        sys_prompt = _V31_IMPLEMENT_SYSTEM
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

        best_rank = (-1, -1, -1, -1, -1)
        enforce_completeness = should_enforce_multifile_completeness(
            plan_parse_ok=mf_plan.parse_ok,
            verified_production_files=prod_files,
        )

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
                    # RC-02: Enforce TestFileWritePolicy BEFORE worktree validation!
                    pdec = self._policy.evaluate_patch(comp.unified_diff)
                    if not pdec.allowed or not pdec.filtered_patch:
                        errs.extend(pdec.errors)
                    else:
                        patch_text = pdec.filtered_patch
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

                        # RC-05: Enforce multi-file completeness ONLY on parsed verified plans!
                        if enforce_completeness and patch_applied:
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
                if extra_ctx:
                    clean_extra = "\n---\n".join(strip_line_number_prefixes(b) for b in extra_ctx.split("\n---\n"))
                    current_prompt = current_prompt.replace(extra_ctx, clean_extra)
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
