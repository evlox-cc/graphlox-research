"""Isolated GraphLox v3.3 Candidate Orchestrator (`v33_orchestrator.py`).

Composes frozen `v3.0`/`v3.1` prompts and workflow primitives (ZERO prompt edits, ZERO edits to
`v3.1` or `v3.2`) with the isolated `v3.3` engineering subsystems:
  - Step 1: Frozen `IssueAnalyzer`.
  - Step 2: `V33RetrievalRefiner` + `AdaptiveDepthContextPackerV33` (score-ordered, AST-proven
            package re-exports, deprecated-wrapper attenuation, intra-file multi-method spans).
  - Step 3A: `StructuredMultiFilePlannerV33` (truncated-JSON repair, explicit failure status,
             implementation vs companion vs test separation, relevance ordering).
  - Step 3B: `AdaptiveContextOrganizerV33` (`module.Class` AST lookup fix, companion inclusion
             guarantee, line-range deduplication).
  - Step 4–6: `AtomicPatchSafetyPipelineV33` (`PatchAuditRecord` preservation) + `ValidationEngine`
              + `RevisionController`.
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
    classify_file_tier,
    strip_line_number_prefixes,
)
from graphlox.product.v31_context_investigation.multifile_planner import MultiFilePlanner
from graphlox.product.v31_context_investigation.v31_orchestrator import _V31_IMPLEMENT_SYSTEM
from graphlox.product.v33_engineering_campaign.context_quality_v33 import (
    AdaptiveContextOrganizerV33,
    AdaptiveDepthContextPackerV33,
)
from graphlox.product.v33_engineering_campaign.patch_safety_v33 import (
    AtomicPatchSafetyPipelineV33,
    PatchAuditRecord,
    PatchTestWriteModeV33,
)
from graphlox.product.v33_engineering_campaign.planner_v33 import (
    PlanStatus,
    StructuredMultiFilePlannerV33,
)
from graphlox.product.v33_engineering_campaign.retrieval_v33 import (
    V33RetrievalConfig,
    V33RetrievalRefiner,
)


@dataclass(frozen=True, slots=True)
class V33OrchestratorConfig:
    exploration_token_budget: int = 2600
    plan_expansion_budget: int = 1100  # 2600 + 1100 = 3700 total Step 3 limit!
    plan_max_tokens: int = 900
    max_revisions: int = 2
    implement_max_tokens: int = 1280
    run_existing_docker_tests: bool = True
    docker_timeout_s: int = 180
    test_write_mode: PatchTestWriteModeV33 = PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT
    retrieval_config: V33RetrievalConfig = V33RetrievalConfig()


class V33CandidateOrchestrator:
    """Isolated v3.3 coding workflow orchestrator preserving frozen prompts & strict budgets."""

    def __init__(self, config: V33OrchestratorConfig | None = None) -> None:
        self._cfg = config or V33OrchestratorConfig()
        self._analyzer = IssueAnalyzer()
        self._planner = StructuredMultiFilePlannerV33()
        self._v31_completeness = MultiFilePlanner()
        self._validator = ValidationEngine()
        self._revisor = RevisionController()
        self._patch_pipeline = AtomicPatchSafetyPipelineV33(self._cfg.test_write_mode)
        self._tok = TiktokenTokenizer()

    def explore_v33(
        self,
        explorer: RepositoryExplorer,
        issue_description: str,
        analysis: Any,
        *,
        token_budget: int = 2600,
    ) -> tuple[ExplorationBundle, dict[str, Any]]:
        """Execute Step 2 v3.3 retrieval + adaptive depth-preserving packing (`<= token_budget`)."""
        refiner = V33RetrievalRefiner(explorer.engine, config=self._cfg.retrieval_config)
        packer = AdaptiveDepthContextPackerV33(explorer._root, tokenizer=self._tok)

        explorer.retrieval_calls += 1
        ret = refiner.retrieve_ranked_candidates(issue_description, token_budget=token_budget)
        packed = packer.pack(
            candidates=ret["ranked_candidates"],
            file_hashes=ret["file_hashes"],
            query_terms=ret["query_terms"],
            intra_file_hits=ret["intra_file_hits"],
            ast_target_symbols=ret["ast_target_symbols"],
            provenance_objects=ret["provenance_objects"],
            token_budget=token_budget,
            explicit_test_task=ret["explicit_test_task"],
        )

        prim_blocks: list[tuple[str, str, int]] = []
        selected_files: list[str] = []
        for blk in packed["rendered_context"].split("\n---\n"):
            if not blk.strip():
                continue
            first = blk.splitlines()[0]
            fp = first[len("FILE: ") :].split(" ")[0].strip() if first.startswith("FILE: ") else ""
            prim_blocks.append((fp, blk, classify_file_tier(fp)))
            if fp and fp not in selected_files:
                selected_files.append(fp)

        # Bounded secondary gap-filler ONLY when slack >= 180 tokens remains (never evicts primary impl!)
        cur_toks = self._tok.count_tokens(packed["rendered_context"])
        follow_terms = " ".join(
            [*analysis.mentioned_files[:3], *analysis.mentioned_symbols[:5], *analysis.search_queries[:1]]
        ).strip()
        if follow_terms and (token_budget - cur_toks) >= 180 and len(selected_files) < 5:
            explorer.retrieval_calls += 1
            sec_ret = refiner.retrieve_ranked_candidates(follow_terms, token_budget=min(750, token_budget - cur_toks))
            sec_packed = packer.pack(
                candidates=sec_ret["ranked_candidates"],
                file_hashes=sec_ret["file_hashes"],
                query_terms=sec_ret["query_terms"],
                intra_file_hits=sec_ret["intra_file_hits"],
                ast_target_symbols=sec_ret["ast_target_symbols"],
                provenance_objects=sec_ret["provenance_objects"],
                token_budget=token_budget - cur_toks - 6,
                explicit_test_task=ret["explicit_test_task"],
            )
            existing_fps = set(selected_files)
            for blk in sec_packed["rendered_context"].split("\n---\n"):
                if not blk.strip():
                    continue
                first = blk.splitlines()[0]
                if not first.startswith("FILE: "):
                    continue
                bfp = first[len("FILE: ") :].split(" ")[0].strip()
                btier = classify_file_tier(bfp)
                if bfp in existing_fps or btier >= 4:
                    continue
                trial_rendered = "\n---\n".join([*(b for _, b, _ in prim_blocks), blk])
                if self._tok.count_tokens(trial_rendered) <= token_budget:
                    prim_blocks.append((bfp, blk, btier))
                    existing_fps.add(bfp)
                    selected_files.append(bfp)

        prim_blocks.sort(key=lambda item: item[2])
        rendered = "\n---\n".join(b for _, b, _ in prim_blocks)
        rel_tests, rels = explorer.discover_related_tests_and_deps(selected_files)
        bundle = ExplorationBundle(
            selected_files=selected_files,
            related_test_files=rel_tests,
            graph_relationships=rels,
            symbol_blocks=[],
            rendered_context=rendered,
            tokens_used=self._tok.count_tokens(rendered),
            retrieval_calls=explorer.retrieval_calls,
        )
        return bundle, ret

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
    ) -> tuple[WorkflowState, list[PatchAuditRecord]]:
        t0_all = time.perf_counter()
        state = WorkflowState(task_id=task_id, repository_id=repository_id)
        snap = Path(snapshot_path).resolve()
        patch_audits: list[PatchAuditRecord] = []

        # STEP 1: Issue Analysis (frozen v3.0 IssueAnalyzer, zero prompt change)
        state.transition(WorkflowStage.ISSUE_ANALYSIS)
        analysis, u1 = self._analyzer.analyze(issue_description, llm_call=llm_call)
        state.record_llm_usage(u1["prompt_tokens"], u1["completion_tokens"], u1["wall_s"])
        state.issue_analysis = analysis.to_dict()

        # STEP 2: Repository Exploration (`V33RetrievalRefiner` + `AdaptiveDepthContextPackerV33`)
        state.transition(WorkflowStage.REPOSITORY_EXPLORATION)
        explorer = RepositoryExplorer(snap, state_dir=state_dir, reuse_shared_lexical_if_present=True)
        organizer = AdaptiveContextOrganizerV33(explorer)
        bundle, ret_meta = self.explore_v33(
            explorer, issue_description, analysis, token_budget=self._cfg.exploration_token_budget
        )
        state.retrieval_calls = bundle.retrieval_calls
        state.exploration = bundle.to_dict()
        state.exploration["provenances"] = ret_meta["provenances"]

        # STEP 3A: Structured Multi-File Planning (`StructuredMultiFilePlannerV33`)
        state.transition(WorkflowStage.IMPLEMENTATION_PLANNING)
        plan_v33, u3 = self._planner.plan(
            issue_description=issue_description,
            analysis=analysis,
            bundle=bundle,
            explorer=explorer,
            provenances=ret_meta["provenance_objects"],
            llm_call=llm_call,
            plan_max_tokens=self._cfg.plan_max_tokens,
        )
        state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
        mf_plan = plan_v33.base_plan
        prod_files = list(mf_plan.verified_existing_files)
        target_symbols = list(mf_plan.verified_symbols or mf_plan.symbols_to_modify)

        # STEP 3B: Adaptive 5-Tier Context Organization (`AdaptiveContextOrganizerV33`)
        total_step3_budget = self._cfg.exploration_token_budget + self._cfg.plan_expansion_budget
        tier_bundle = organizer.organize_5tier_context_v33(
            bundle=bundle,
            target_files=prod_files,
            target_symbols=list(dict.fromkeys([*target_symbols, *analysis.mentioned_symbols[:6]])),
            ast_target_symbols=ret_meta["ast_target_symbols"],
            query_terms=ret_meta["query_terms"],
            total_budget=total_step3_budget,
            strip_prefixes=True,
        )
        enriched_context = tier_bundle.rendered_context
        delivered_files = set(tier_bundle.selected_files)
        state.exploration["context_ordering_mode"] = "v33_adaptive_5tier"
        state.exploration["tier_tokens"] = tier_bundle.tier_tokens
        state.exploration["tier_files"] = tier_bundle.tier_files

        mf_plan = replace(mf_plan, expanded_symbol_blocks_count=tier_bundle.target_symbol_count)
        plan_v33 = replace(plan_v33, base_plan=mf_plan)
        state.plan = plan_v33.to_dict()

        plan_summary = (
            f"Root cause: {mf_plan.root_cause}\n"
            f"Affected files ({len(prod_files)}): {', '.join(prod_files)}\n"
            f"Target symbols: {', '.join(target_symbols)}\n"
            f"Per-file changes:\n"
            + "\n".join(f"  - {c}" for c in mf_plan.proposed_changes)
            + ("\nTargeted tests: " + ", ".join(mf_plan.targeted_tests) if mf_plan.targeted_tests else "")
        )

        # Reuse exact frozen `_V31_IMPLEMENT_SYSTEM` prompt (zero prompt changes!)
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
        enforce_completeness = (
            plan_v33.plan_status in (PlanStatus.VERIFIED_COMPLETE, PlanStatus.REPAIRED_VERIFIED)
            and mf_plan.parse_ok
            and len(prod_files) >= 2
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
                    audit_rec = self._patch_pipeline.evaluate_and_apply(
                        snapshot_root=snap,
                        raw_model_output=raw,
                        compiled_or_extracted_diff=comp.unified_diff,
                        issue_description=issue_description,
                        apply_in_place=False,
                    )
                    patch_audits.append(audit_rec)
                    if not audit_rec.allowed_by_policy or audit_rec.application_result != "applied_clean":
                        errs.extend(audit_rec.validation_errors)
                    else:
                        patch_text = audit_rec.parsed_diff
                        patch_valid = True
                        patch_applied = True
                        syntax_ok = audit_rec.syntax_ok

                        if self._cfg.run_existing_docker_tests and docker_image and base_test_command and patch_text:
                            state.transition(WorkflowStage.VALIDATION)
                            val = self._validator.validate(
                                snapshot_path=snap,
                                patch_text=patch_text,
                                repo_id=repository_id,
                                docker_image=docker_image,
                                base_test_command=base_test_command,
                                run_existing_docker_tests=True,
                                timeout_s=self._cfg.docker_timeout_s,
                            )
                            ex_exec = val.existing_tests_executed
                            ex_pass = val.existing_tests_passed
                            test_tail = val.test_output_tail
                            errs.extend(val.errors)

                        if enforce_completeness and patch_applied:
                            missing_planned_files = self._v31_completeness.check_multifile_completeness(
                                plan=mf_plan,
                                patched_files=list(audit_rec.changed_files),
                                delivered_files=delivered_files,
                            )
                            if missing_planned_files:
                                errs.append(
                                    f"Incomplete multi-file implementation: plan requires edits to {missing_planned_files}, "
                                    f"but patch only modified {list(audit_rec.changed_files)}."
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
                        t1_m, _, _ = organizer.extract_target_symbol_blocks_v33(
                            mfp,
                            [*ret_meta["ast_target_symbols"].get(mfp, []), *target_symbols[:4]],
                            ret_meta["query_terms"],
                            max_method_lines=75,
                        )
                        if t1_m:
                            mf_snips.append(t1_m)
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
        return state, patch_audits
