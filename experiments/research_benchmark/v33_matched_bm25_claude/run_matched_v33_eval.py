"""Final Controlled, Matched Evaluation Runner — BM25 Baseline vs Frozen GraphLox v3.3.0-rc1.

SCIENTIFIC CONTROL:
  - System A (`bm25`): Pure BM25 lexical retrieval (`graph_expansion=False`, `literals=False`,
    `evidence_weighting=False`, `hub_damping=False`, `diversity_packing=False`,
    `vendor_attenuation=False`, `non_prod_attenuation=False`, zero AST re-export/companion
    provenance).
  - System B (`graphlox_v33`): Exact frozen `V33CandidateOrchestrator` (`v3.3.0-rc1`).
  - Shared identically across BOTH arms:
      * Exact same `claude-sonnet-5-6` adapter (`thinking={"type":"adaptive"}`,
        `output_config={"effort":"low"}`, `+2048` headroom, zero `temperature`).
      * Exact same per-task Step 1 `IssueAnalysis` (eliminates Step 1 variance & saves spend).
      * Exact same `StructuredMultiFilePlannerV33`, `AdaptiveContextOrganizerV33`
        (`total_budget = 3,700`, `Step 2 = 2,600`), `_V31_IMPLEMENT_SYSTEM` prompt,
        `AtomicPatchSafetyPipelineV33(PRODUCTION_ONLY_REJECT)`, `ValidationEngine`,
        `RevisionController`, and `run_swebench_docker_eval_v33`.
      * Absolute hard spending ceiling: $2.50 USD (fail-closed safe stop at $2.48 USD).
      * ZERO access to the 40-task Held-Out dataset.
      * ZERO modifications to any frozen v3.1, v3.2, or v3.3.0-rc1 file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
CAMP_OLD = ROOT / "experiments/research_benchmark/overnight_full_campaign"
CAMP_CLAUDE = ROOT / "experiments/research_benchmark/claude_sonnet_56_evaluation"
CAMP_V33_AUDIT = ROOT / "experiments/research_benchmark/v33_comprehensive_audit"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(CAMP_CLAUDE))
sys.path.insert(0, str(CAMP_V33_AUDIT))

from anthropic_budget_adapter import BudgetGuardedAnthropicCaller, LOCKED_MODEL_ID, SONNET_56_PRICING
from graphlox.live_eval.spending import SpendingLimitConfig, SpendingLimitExceededError
from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v29_debug import (
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
)
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis, IssueAnalyzer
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
from graphlox.product.v33_engineering_campaign import (
    AdaptiveContextOrganizerV33,
    AtomicPatchSafetyPipelineV33,
    PatchTestWriteModeV33,
    PlanStatus,
    StructuredMultiFilePlannerV33,
    V33CandidateOrchestrator,
    V33OrchestratorConfig,
    V33_VERSION,
    run_swebench_docker_eval_v33,
)
from run_v33_3way_audit import measure_context_stage

DEV5 = (
    "django__django-16256",
    "matplotlib__matplotlib-24870",
    "pydata__xarray-3993",
    "pytest-dev__pytest-8399",
    "scikit-learn__scikit-learn-10297",
)
VAL5 = (
    "astropy__astropy-8707",
    "django__django-13512",
    "matplotlib__matplotlib-25479",
    "psf__requests-1766",
    "pydata__xarray-3095",
)

STEP2_BUDGET = 2600
STEP3_BUDGET = 3700
PLAN_EXPANSION_BUDGET = STEP3_BUDGET - STEP2_BUDGET  # 1100
HARD_SPEND_CAP_USD = 2.50
SAFE_STOP_CAP_USD = 2.48
PER_CALL_CAP_USD = 0.25

V32_LOCKED_SNAPSHOT = {
    "experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json": "a92e2ed83e444fc2d8fa05ba1f6449cd285b5657b4ddc8c9818850c37f41c601",
    "src/graphlox/product/v32_bottleneck_corrections/__init__.py": "705a3737aa22b31c2e578a184319ed29203a2e5d6d09bdbe078000a28aee07b7",
    "src/graphlox/product/v32_bottleneck_corrections/context_packer_v32.py": "535341ae95e08614a64d56a3b9f7a1009142fae7ee618f02871c5990049d772e",
    "src/graphlox/product/v32_bottleneck_corrections/patch_safety_policy.py": "57c0d699de352aa91731a1a1b4eee741541f3554b84cfd8476c6f38409b6de58",
    "src/graphlox/product/v32_bottleneck_corrections/planning_fixes.py": "91d43c8a1670cd81d5c18459aa579f3c7aa3ef21889972223ca5e5ee0373a4b0",
    "src/graphlox/product/v32_bottleneck_corrections/retrieval_fixes.py": "b61a05f1e3f8b49e51b94b7769db94c38c6539f25cd1d2372816e4ba6ea06eea",
    "src/graphlox/product/v32_bottleneck_corrections/swebench_evaluator.py": "77328282209ea38048fd2ce5c0e4f4ac8377b9db28c4831dfa69977f2c2ffea7",
    "src/graphlox/product/v32_bottleneck_corrections/v32_orchestrator.py": "9db3a4607a86c6999e2467f6d886538c16f1084afecd86559d0c130ffed5518b",
    "tests/unit/product/test_v32_bottleneck_corrections.py": "a29343d93e78da13e1fa1a7067da0a5bbc2366b53d84096cf5d02ecf069376dd",
    "tests/unit/product/test_v32_context_packing.py": "b6b76f3e8234836ff2c7697366e0cb2d75e5ca372237a676b513caafe277449b",
}


def load_anthropic_key_safely() -> None:
    if os.environ.get("ANTHROPIC_API_KEY", "").strip():
        return
    env_p = ROOT / ".env.local"
    if not env_p.is_file():
        return
    for ln in env_p.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            k = k.strip().removeprefix("export ").strip()
            if k == "ANTHROPIC_API_KEY":
                os.environ[k] = v.strip().strip('"').strip("'")
                return


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_all_protected_and_manifests() -> dict[str, str]:
    checks = [
        ("core_protected_11", ROOT / "experiments/research_benchmark/environment/protected_checksums.json", True),
        ("frozen_v28_3", ROOT / "experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json", False),
        ("frozen_v28_cr_6", ROOT / "experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json", False),
        ("frozen_v29_6", ROOT / "experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json", False),
        ("frozen_v30_9", ROOT / "experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json", False),
        ("frozen_v31_6", ROOT / "experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json", False),
    ]
    results: dict[str, str] = {}
    tot_ok = tot_all = 0
    for label, mp, nested in checks:
        d = json.loads(mp.read_text(encoding="utf-8"))
        ok = n = 0
        for rel, val in sorted(d["files"].items()):
            exp = val["expected"] if nested else val
            fp = Path(rel) if Path(rel).is_absolute() else (ROOT / rel)
            n += 1
            tot_all += 1
            assert fp.is_file(), f"MISSING PROTECTED FILE ({label}): {rel}"
            assert sha256_file(fp) == exp, f"CHECKSUM MISMATCH ({label}): {rel}"
            ok += 1
            tot_ok += 1
        results[label] = f"{ok}/{n} OK"
    results["original_41_total"] = f"{tot_ok}/{tot_all} OK"

    mv33 = json.loads((CAMP_V33_AUDIT / "V33_FROZEN_MANIFEST.json").read_text(encoding="utf-8"))
    v33_ok = 0
    for rel, exp in mv33["v33_files_sha256"].items():
        fp = ROOT / rel
        assert fp.is_file() and sha256_file(fp) == exp, f"V3.3 MANIFEST MISMATCH: {rel}"
        v33_ok += 1
    results["v33_manifest"] = f"{v33_ok}/{len(mv33['v33_files_sha256'])} OK"

    v32_ok = 0
    for rel, exp in V32_LOCKED_SNAPSHOT.items():
        fp = ROOT / rel
        assert fp.is_file() and sha256_file(fp) == exp, f"V3.2 SNAPSHOT MISMATCH: {rel}"
        v32_ok += 1
    results["v32_locked_snapshot"] = f"{v32_ok}/{len(V32_LOCKED_SNAPSHOT)} OK"
    return results


def explore_bm25_pure(
    explorer: RepositoryExplorer,
    issue_description: str,
    *,
    token_budget: int = STEP2_BUDGET,
) -> tuple[ExplorationBundle, dict[str, Any]]:
    """Pure BM25 lexical baseline: NO graph expansion, NO literals, NO AST provenance, NO attenuation."""
    explorer.retrieval_calls += 1
    cfg_bm25 = replace(
        explorer.engine._config,
        enable_graph_expansion=False,
        enable_literals=False,
        enable_evidence_weighting=False,
        enable_hub_damping=False,
        enable_diversity_packing=False,
        enable_vendor_attenuation=False,
        enable_non_prod_attenuation=False,
    )
    res = explorer.engine.context(
        issue_description,
        token_budget=token_budget,
        config_override=cfg_bm25,
    )
    # Preserve score order from packed blocks (never alphabetical)
    ordered_selected: list[str] = []
    for blk in res["rendered_context"].split("\n---\n"):
        if not blk.strip():
            continue
        first = blk.splitlines()[0]
        if first.startswith("FILE: "):
            fp = first[6:].split(" ")[0].strip()
            if fp and fp not in ordered_selected:
                ordered_selected.append(fp)
    if not ordered_selected:
        ordered_selected = list(res["selected_files"])
    bundle = ExplorationBundle(
        selected_files=ordered_selected,
        related_test_files=[],
        graph_relationships=[],
        symbol_blocks=[],
        rendered_context=res["rendered_context"],
        tokens_used=int(res["tokens_used"]),
        retrieval_calls=explorer.retrieval_calls,
    )
    ranked_files = list(res.get("ranked_files") or ordered_selected)
    ret_meta = {
        "ranked_files": ranked_files,
        "provenances": [],
        "provenance_objects": (),
        "ast_target_symbols": {},
        "query_terms": set(),
    }
    return bundle, ret_meta


def run_single_arm_with_shared_analysis(
    *,
    arm: str,
    task_id: str,
    repository_id: str,
    snapshot_path: Path,
    state_dir: Path,
    issue_description: str,
    shared_analysis: IssueAnalysis,
    llm_call: Any,
    docker_image: str,
    base_test_command: str,
) -> tuple[WorkflowState, list[dict[str, Any]], dict[str, Any]]:
    """Run Steps 2–6 for one arm with identical Step 1 IssueAnalysis, prompts, budgets, safety, and validator."""
    t0_all = time.perf_counter()
    tok = TiktokenTokenizer()
    state = WorkflowState(task_id=task_id, repository_id=repository_id)
    state.issue_analysis = shared_analysis.to_dict()
    patch_audits: list[dict[str, Any]] = []

    planner = StructuredMultiFilePlannerV33()
    v31_completeness = MultiFilePlanner()
    validator = ValidationEngine()
    revisor = RevisionController()
    patch_pipeline = AtomicPatchSafetyPipelineV33(PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT)
    orch_v33 = V33CandidateOrchestrator(
        V33OrchestratorConfig(
            exploration_token_budget=STEP2_BUDGET,
            plan_expansion_budget=PLAN_EXPANSION_BUDGET,
            plan_max_tokens=900,
            max_revisions=2,
            implement_max_tokens=1280,
            run_existing_docker_tests=True,
            docker_timeout_s=180,
            test_write_mode=PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT,
        )
    )

    # STEP 2: ONLY EXPERIMENTAL DIFFERENCE (`bm25` vs `graphlox_v33`)
    state.transition(WorkflowStage.REPOSITORY_EXPLORATION)
    explorer = RepositoryExplorer(snapshot_path, state_dir=state_dir, reuse_shared_lexical_if_present=True)
    organizer = AdaptiveContextOrganizerV33(explorer)
    t_ret0 = time.perf_counter()
    if arm == "bm25":
        bundle, ret_meta = explore_bm25_pure(explorer, issue_description, token_budget=STEP2_BUDGET)
    else:
        bundle, ret_meta = orch_v33.explore_v33(
            explorer, issue_description, shared_analysis, token_budget=STEP2_BUDGET
        )
    retrieval_latency_ms = round((time.perf_counter() - t_ret0) * 1000.0, 1)

    state.retrieval_calls = bundle.retrieval_calls
    state.exploration = bundle.to_dict()
    state.exploration["provenances"] = ret_meta["provenances"]
    state.exploration["retrieval_latency_ms"] = retrieval_latency_ms
    state.exploration["ranked_files"] = list(ret_meta["ranked_files"])

    # STEP 3A: Identical StructuredMultiFilePlannerV33
    state.transition(WorkflowStage.IMPLEMENTATION_PLANNING)
    plan_v33, u3 = planner.plan(
        issue_description=issue_description,
        analysis=shared_analysis,
        bundle=bundle,
        explorer=explorer,
        provenances=ret_meta["provenance_objects"],
        llm_call=llm_call,
        plan_max_tokens=900,
    )
    state.record_llm_usage(u3["prompt_tokens"], u3["completion_tokens"], u3["wall_s"])
    mf_plan = plan_v33.base_plan
    prod_files = list(mf_plan.verified_existing_files)
    target_symbols = list(mf_plan.verified_symbols or mf_plan.symbols_to_modify)

    # STEP 3B: Identical AdaptiveContextOrganizerV33 (<= 3,700 tokens)
    tier_bundle = organizer.organize_5tier_context_v33(
        bundle=bundle,
        target_files=prod_files,
        target_symbols=list(dict.fromkeys([*target_symbols, *shared_analysis.mentioned_symbols[:6]])),
        ast_target_symbols=ret_meta["ast_target_symbols"],
        query_terms=ret_meta["query_terms"],
        total_budget=STEP3_BUDGET,
        strip_prefixes=True,
    )
    enriched_context = tier_bundle.rendered_context
    delivered_files = set(tier_bundle.selected_files)
    assert tok.count_tokens(enriched_context) <= STEP3_BUDGET, f"{arm} exceeded Step 3 budget!"

    state.exploration["context_ordering_mode"] = f"{arm}_adaptive_5tier"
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

    sys_prompt = _V31_IMPLEMENT_SYSTEM
    current_prompt = (
        f"## Issue Analysis\n"
        f"- Bug: {shared_analysis.bug_summary}\n"
        f"- Current: {shared_analysis.current_behavior}\n"
        f"- Expected: {shared_analysis.expected_behavior}\n\n"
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

    for attempt_idx in range(0, 3):  # max_revisions=2 -> up to 3 attempts
        stage = WorkflowStage.IMPLEMENTATION if attempt_idx == 0 else WorkflowStage.FAILURE_ANALYSIS_REVISION
        state.transition(stage)

        gen = llm_call(sys_prompt, current_prompt, 1280)
        state.record_llm_usage(
            gen.get("prompt_tokens", 0), gen.get("completion_tokens", 0), gen.get("wall_s", 0.0)
        )
        raw = gen.get("raw_response", "") if gen.get("ok") else ""
        errs: list[str] = []
        edits = []
        patch_text: str | None = None
        compile_ok = patch_valid = patch_applied = syntax_ok = ex_exec = ex_pass = False
        test_tail = ""
        missing_planned_files: list[str] = []

        if not gen.get("ok"):
            errs.append(f"LLM generation error: {gen.get('error', 'unknown')}")
        else:
            rep_flag, rep_reason = detect_repetition_or_truncation(raw)
            if rep_flag and rep_reason:
                errs.append(rep_reason)
            edits = extract_search_replace_blocks_v29(raw)
            comp = compile_search_replace_to_diff_v29(snapshot_path, edits)
            compile_ok = comp.ok
            if not comp.ok:
                errs.extend(comp.errors)
            elif comp.unified_diff:
                audit_rec = patch_pipeline.evaluate_and_apply(
                    snapshot_root=snapshot_path,
                    raw_model_output=raw,
                    compiled_or_extracted_diff=comp.unified_diff,
                    issue_description=issue_description,
                    apply_in_place=False,
                )
                patch_audits.append(audit_rec.to_dict())
                if not audit_rec.allowed_by_policy or audit_rec.application_result != "applied_clean":
                    errs.extend(audit_rec.validation_errors)
                else:
                    patch_text = audit_rec.parsed_diff
                    patch_valid = True
                    patch_applied = True
                    syntax_ok = audit_rec.syntax_ok

                    state.transition(WorkflowStage.VALIDATION)
                    val = validator.validate(
                        snapshot_path=snapshot_path,
                        patch_text=patch_text,
                        repo_id=repository_id,
                        docker_image=docker_image,
                        base_test_command=base_test_command,
                        run_existing_docker_tests=True,
                        timeout_s=180,
                    )
                    ex_exec = val.existing_tests_executed
                    ex_pass = val.existing_tests_passed
                    test_tail = val.test_output_tail
                    errs.extend(val.errors)

                    if enforce_completeness and patch_applied:
                        missing_planned_files = v31_completeness.check_multifile_completeness(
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

        if attempt_idx < 2:
            current_prompt, extra_ctx = revisor.build_revision_prompt(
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
    extra_meta = {
        "retrieval_latency_ms": retrieval_latency_ms,
        "final_context_tokens": tok.count_tokens(enriched_context),
        "final_prompt_serialized": current_prompt,
        "delivered_files": list(tier_bundle.selected_files),
        "initial_impl_prompt_tokens": tok.count_tokens(
            f"## Issue Analysis\n- Bug: {shared_analysis.bug_summary}\n"
            f"- Current: {shared_analysis.current_behavior}\n"
            f"- Expected: {shared_analysis.expected_behavior}\n\n"
            f"## Verified Implementation Plan\n{plan_summary}\n\n"
            f"## Retrieved Verbatim Repository Source\n{enriched_context}"
        ),
    }
    return state, patch_audits, extra_meta


def phase_pregen(tasks_map: dict[str, Any], gt_all: dict[str, Any]) -> None:
    """Offline context pre-generation & inspection for ALL 10 tasks × 2 arms ($0.00 spent)."""
    tok = TiktokenTokenizer()
    prompts_dir = OUT_DIR / "serialized_prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    ret_out: dict[str, Any] = {"development": [], "validation": []}

    orch_v33 = V33CandidateOrchestrator(
        V33OrchestratorConfig(exploration_token_budget=STEP2_BUDGET, plan_expansion_budget=PLAN_EXPANSION_BUDGET)
    )
    print("=== PHASE A: OFFLINE CONTEXT PRE-GENERATION (BM25 vs Frozen v3.3.0-rc1, $0.00) ===")
    for split, tids in (("development", DEV5), ("validation", VAL5)):
        for tid in tids:
            t = tasks_map[tid]
            gt = gt_all[tid]
            snap = Path(t["snapshot_path"])
            idx_dir = CAMP_OLD / "retrieval/indexes" / tid
            gf = list(gt["expected_files_evaluation_only"])
            gs = list(gt.get("expected_symbols_evaluation_only") or [])

            # Offline heuristic IssueAnalysis solely for pre-generation inspection (live run creates shared LLM IssueAnalysis)
            ia_off, _ = IssueAnalyzer().analyze(t["task_description"], llm_call=None)

            row: dict[str, Any] = {"task_id": tid, "gold_files": gf, "gold_symbols": gs}
            for arm in ("bm25", "graphlox_v33"):
                exp = RepositoryExplorer(snap, state_dir=idx_dir, reuse_shared_lexical_if_present=True)
                org = AdaptiveContextOrganizerV33(exp)
                t0 = time.perf_counter()
                if arm == "bm25":
                    bundle, ret_meta = explore_bm25_pure(exp, t["task_description"], token_budget=STEP2_BUDGET)
                else:
                    bundle, ret_meta = orch_v33.explore_v33(
                        exp, t["task_description"], ia_off, token_budget=STEP2_BUDGET
                    )
                ret_ms = round((time.perf_counter() - t0) * 1000.0, 1)

                s2_prod = [f for f in bundle.selected_files if classify_file_tier(f) == 3]
                tb = org.organize_5tier_context_v33(
                    bundle=bundle,
                    target_files=s2_prod[:4],
                    target_symbols=list(ia_off.mentioned_symbols[:6]),
                    ast_target_symbols=ret_meta["ast_target_symbols"],
                    query_terms=ret_meta["query_terms"],
                    total_budget=STEP3_BUDGET,
                    strip_prefixes=True,
                )
                assert tok.count_tokens(bundle.rendered_context) <= STEP2_BUDGET
                assert tok.count_tokens(tb.rendered_context) <= STEP3_BUDGET

                ranked_files = list(ret_meta["ranked_files"])
                gold_ranks = {g: (ranked_files.index(g) + 1 if g in ranked_files else None) for g in gf}
                best_r = min((r for r in gold_ranks.values() if r is not None), default=None)
                mrr = round(1.0 / best_r, 4) if best_r is not None else 0.0

                s2_m = measure_context_stage(
                    bundle.rendered_context, bundle.selected_files,
                    snap=snap, gold_files=gf, gold_syms=gs, tok=tok, budget_limit=STEP2_BUDGET,
                )
                s3_m = measure_context_stage(
                    tb.rendered_context, tb.selected_files,
                    snap=snap, gold_files=gf, gold_syms=gs, tok=tok, budget_limit=STEP3_BUDGET,
                    tier1_symbol_count=tb.target_symbol_count, step2_prod_files=s2_prod,
                )
                (prompts_dir / f"{tid}__{arm}__pregen_context.txt").write_text(tb.rendered_context, encoding="utf-8")
                row[arm] = {
                    "retrieval_latency_ms": ret_ms,
                    "ranked_files_top20": ranked_files[:20],
                    "gold_ranks": gold_ranks,
                    "mrr": mrr,
                    "step2": s2_m,
                    "step3_final": s3_m,
                    "tier_tokens": tb.tier_tokens,
                    "provenances_count": len(ret_meta["provenances"]),
                }
            ret_out[split].append(row)
            b3, g3 = row["bm25"]["step3_final"], row["graphlox_v33"]["step3_final"]
            print(
                f"{split[:3].upper()} | {tid:32s} | "
                f"MRR {row['bm25']['mrr']:.2f}->{row['graphlox_v33']['mrr']:.2f} | "
                f"FRec {b3['gold_file_recall']:.2f}->{g3['gold_file_recall']:.2f} | "
                f"Sym {b3['gold_symbol_recall']:.2f}->{g3['gold_symbol_recall']:.2f} | "
                f"GLine {b3['gold_line_coverage']:.2f}->{g3['gold_line_coverage']:.2f} | "
                f"RelTok {b3['relevant_prod_tokens']:4d}->{g3['relevant_prod_tokens']:4d} | "
                f"DropProd {b3['context_truncated_prod_files']}->{g3['context_truncated_prod_files']}"
            )

    (OUT_DIR / "RAW_RETRIEVAL_RESULTS.json").write_text(
        json.dumps(ret_out, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Saved pre-generated retrieval & context audit to {OUT_DIR / 'RAW_RETRIEVAL_RESULTS.json'}")


def phase_live_run(tasks_map: dict[str, Any], gt_all: dict[str, Any], tp_all: dict[str, Any]) -> None:
    load_anthropic_key_safely()
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise SystemExit("ABORT: ANTHROPIC_API_KEY missing.")

    runs_dir = OUT_DIR / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    shared_ia_dir = OUT_DIR / "shared_issue_analysis"
    shared_ia_dir.mkdir(parents=True, exist_ok=True)
    base_cache_dir = OUT_DIR / "docker_base_cache"
    base_cache_dir.mkdir(parents=True, exist_ok=True)
    # Seed unmodified base cache logs from v32_candidate_verification where already computed
    v32_raw_logs = ROOT / "experiments/research_benchmark/v32_candidate_verification/raw_replay_outputs"
    for bl in v32_raw_logs.glob("*__base.log"):
        dst = base_cache_dir / bl.name
        if not dst.is_file():
            dst.write_text(bl.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")

    ledger_path = OUT_DIR / "api_usage_ledger.jsonl"
    pricing = SpendingLimitConfig(
        max_usd_per_run=PER_CALL_CAP_USD,
        max_cumulative_usd=SAFE_STOP_CAP_USD,
        input_cost_per_1m_usd=SONNET_56_PRICING.input_cost_per_1m_usd,
        output_cost_per_1m_usd=SONNET_56_PRICING.output_cost_per_1m_usd,
        cache_read_cost_per_1m_usd=SONNET_56_PRICING.cache_read_cost_per_1m_usd,
        cache_creation_cost_per_1m_usd=SONNET_56_PRICING.cache_creation_cost_per_1m_usd,
    )
    llm = BudgetGuardedAnthropicCaller(
        ledger_path=ledger_path,
        model_id=LOCKED_MODEL_ID,
        pricing=pricing,
        hard_credit_usd=HARD_SPEND_CAP_USD,
    )

    analyzer = IssueAnalyzer()
    ordered_tasks = [("development", tid) for tid in DEV5] + [("validation", tid) for tid in VAL5]

    print(f"=== PHASE B: LIVE MATCHED EVALUATION (20 RUNS, HARD CAP ${HARD_SPEND_CAP_USD:.2f}, SAFE STOP ${SAFE_STOP_CAP_USD:.2f}) ===")
    print(f"Starting cumulative spend: ${llm.summary().total_cost_usd:.6f}")

    for idx_t, (split, tid) in enumerate(ordered_tasks):
        t = tasks_map[tid]
        gt = gt_all[tid]
        snap = Path(t["snapshot_path"])
        idx_dir = CAMP_OLD / "retrieval/indexes" / tid

        # Alternate execution order across tasks to prevent any order bias
        arm_order = ("bm25", "graphlox_v33") if (idx_t % 2 == 0) else ("graphlox_v33", "bm25")

        # Shared Step 1 IssueAnalysis (1 call per task, identical across both arms!)
        ia_file = shared_ia_dir / f"{tid}.json"
        if ia_file.is_file():
            ia_d = json.loads(ia_file.read_text(encoding="utf-8"))
            shared_ia = IssueAnalysis(
                bug_summary=ia_d["bug_summary"],
                current_behavior=ia_d["current_behavior"],
                expected_behavior=ia_d["expected_behavior"],
                constraints=tuple(ia_d["constraints"]),
                mentioned_files=tuple(ia_d["mentioned_files"]),
                mentioned_symbols=tuple(ia_d["mentioned_symbols"]),
                search_queries=tuple(ia_d["search_queries"]),
                used_llm=ia_d["used_llm"],
                parse_ok=ia_d["parse_ok"],
            )
        else:
            if not llm.can_afford_task(0.06):
                print(f"[BUDGET STOP] Insufficient headroom for Step 1 of {tid}.")
                break
            llm.set_context(task_id=f"{tid}__shared_step1", split=split)
            try:
                shared_ia, _ = analyzer.analyze(t["task_description"], llm_call=llm)
            except SpendingLimitExceededError as exc:
                print(f"[BUDGET STOP] {exc}")
                break
            ia_file.write_text(json.dumps(shared_ia.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")

        for arm in arm_order:
            run_file = runs_dir / f"{split}__{tid}__{arm}.json"
            if run_file.is_file():
                continue

            # Reserve conservative minimum budget for a run before starting (never exceed $2.48 safe stop!)
            if not llm.can_afford_task(0.09):
                print(f"[BUDGET STOP] Remaining safe budget ${llm.summary().remaining_safe_budget_usd:.4f} < $0.09 before {tid} ({arm}).")
                _export_raw_aggregates(runs_dir, ledger_path)
                return

            llm.set_context(task_id=f"{tid}__{arm}", split=split)
            spend_before = llm.summary().total_cost_usd
            budget_stopped = False
            try:
                state, audits, extra = run_single_arm_with_shared_analysis(
                    arm=arm,
                    task_id=tid,
                    repository_id=t["repository_id"],
                    snapshot_path=snap,
                    state_dir=idx_dir,
                    issue_description=t["task_description"],
                    shared_analysis=shared_ia,
                    llm_call=llm,
                    docker_image=gt["docker_image"],
                    base_test_command=gt["test_command"],
                )
            except SpendingLimitExceededError as exc:
                print(f"[SPENDING GUARD TRIGGERED on {tid} ({arm})]: {exc}")
                budget_stopped = True
                _export_raw_aggregates(runs_dir, ledger_path)
                return

            spend_after = llm.summary().total_cost_usd
            arm_cost = round(spend_after - spend_before, 6)

            # Official SWE-bench Docker evaluation (`evaluator_v33`)
            official: dict[str, Any] = {
                "executed": False,
                "verdict": "UNRESOLVED",
                "verdict_reason": "No applicable patch produced.",
                "resolved_official_f2p": False,
                "model_patch_applied": False,
                "official_test_patch_applied": False,
                "exit_code": -1,
            }
            if state.best_patch:
                official = run_swebench_docker_eval_v33(
                    task_id=tid,
                    repo_id=t["repository_id"],
                    docker_image=gt["docker_image"],
                    model_patch=state.best_patch,
                    official_test_patch=tp_all[tid],
                    test_command=gt["test_command"],
                    fail_to_pass_tests=gt["fail_to_pass_tests"],
                    base_cache_dir=base_cache_dir,
                )

            rec = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "split": split,
                "task_id": tid,
                "repository_id": t["repository_id"],
                "arm": arm,
                "version": V33_VERSION if arm == "graphlox_v33" else "bm25_pure",
                "model": LOCKED_MODEL_ID,
                "arm_cost_usd": arm_cost,
                "cumulative_campaign_cost_usd": spend_after,
                "budget_stopped": budget_stopped,
                "retrieval_latency_ms": extra["retrieval_latency_ms"],
                "final_context_tokens": extra["final_context_tokens"],
                "delivered_files": extra["delivered_files"],
                "patch_audits": audits,
                "official_verification": official,
                "workflow_state": state.to_dict(),
            }
            run_file.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(
                f"[{split[:3].upper()}] {tid:32s} | {arm:12s} | "
                f"verdict={official['verdict']:12s} | f2p={official.get('all_fail_to_pass_passed')} | "
                f"cost=${arm_cost:.4f} | cum=${spend_after:.4f} | wall={state.total_wall_s:.1f}s"
            )

    _export_raw_aggregates(runs_dir, ledger_path)


def _export_raw_aggregates(runs_dir: Path, ledger_path: Path) -> None:
    """Export required RAW_API_USAGE.json, RAW_PATCH_RESULTS.json, RAW_DOCKER_EVALUATION.json."""
    ledger_entries = [
        json.loads(ln)
        for ln in ledger_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ] if ledger_path.is_file() else []
    tot_cost = round(sum(float(e.get("actual_cost_usd") or 0.0) for e in ledger_entries), 6)
    (OUT_DIR / "RAW_API_USAGE.json").write_text(
        json.dumps(
            {
                "model": LOCKED_MODEL_ID,
                "hard_cap_usd": HARD_SPEND_CAP_USD,
                "safe_stop_cap_usd": SAFE_STOP_CAP_USD,
                "total_requests": len(ledger_entries),
                "total_cost_usd": tot_cost,
                "total_input_tokens": sum(int(e.get("input_tokens") or 0) for e in ledger_entries),
                "total_output_tokens": sum(int(e.get("output_tokens") or 0) for e in ledger_entries),
                "total_thinking_tokens": sum(int(e.get("thinking_tokens") or 0) for e in ledger_entries),
                "entries": ledger_entries,
            },
            indent=2,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )

    patch_rows: list[dict[str, Any]] = []
    docker_rows: list[dict[str, Any]] = []
    for rf in sorted(runs_dir.glob("*.json")):
        d = json.loads(rf.read_text(encoding="utf-8"))
        ws = d["workflow_state"]
        patch_rows.append({
            "split": d["split"],
            "task_id": d["task_id"],
            "arm": d["arm"],
            "attempts_count": len(ws.get("attempts", [])),
            "best_attempt_index": ws.get("best_attempt_index"),
            "best_patch": ws.get("best_patch"),
            "termination_reason": ws.get("termination_reason"),
            "patch_audits": d.get("patch_audits", []),
        })
        docker_rows.append({
            "split": d["split"],
            "task_id": d["task_id"],
            "arm": d["arm"],
            "official_verification": d["official_verification"],
        })

    (OUT_DIR / "RAW_PATCH_RESULTS.json").write_text(
        json.dumps(patch_rows, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (OUT_DIR / "RAW_DOCKER_EVALUATION.json").write_text(
        json.dumps(docker_rows, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("pregen", "run", "export"), required=True)
    args = parser.parse_args()

    ck = verify_all_protected_and_manifests()
    print("CHECKSUM PREFLIGHT:", ck)

    tasks_all = {
        t["task_id"]: t
        for t in json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
    }
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text(encoding="utf-8"))
    tp_all = json.loads((ROOT / "research/phase4_execution/swebench_test_patches.json").read_text(encoding="utf-8"))["test_patches"]

    # Hard assertion: NEVER access Held-Out tasks!
    for tid in (*DEV5, *VAL5):
        assert tasks_all[tid]["split"] in ("development", "validation"), f"Forbidden split on {tid}!"

    if args.phase == "pregen":
        phase_pregen(tasks_all, gt_all)
    elif args.phase == "run":
        phase_live_run(tasks_all, gt_all, tp_all)
    else:
        _export_raw_aggregates(OUT_DIR / "runs", OUT_DIR / "api_usage_ledger.jsonl")


if __name__ == "__main__":
    main()
