"""Reproducible 3-Way Offline Benchmark & Audit Runner — Frozen v3.1 vs Locked v3.2 vs Candidate v3.3.

STRICT GUARANTEES:
  - Zero paid API calls ($0.00), zero Ollama calls, zero model downloads.
  - Zero access to the 40-task Held-Out dataset (`FROZEN_DEV5` and `FROZEN_VAL5` ONLY).
  - Exact same datasets, saved Step 1 IssueAnalysis inputs, token budgets (`Step 2 = 2,600`,
    `Step 3 = 3,700`), and identical metric formulas across all three arms.
  - Measures Step 2, Step 3, and Final Serialized Implementation Prompt separately, covering
    all 13 mandatory Section 4 metrics, Section 3 retrieval metrics, Section 5 planning replay,
    Section 6 patch safety replay, and Section 7 evaluator replay.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v29_debug import (
    compile_search_replace_to_diff_v29,
    extract_search_replace_blocks_v29,
)
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import RepositoryExplorer
from graphlox.product.v31_context_investigation.context_organizer import (
    FiveTierContextOrganizer,
    classify_file_tier,
)
from graphlox.product.v31_context_investigation.multifile_planner import _parse_json_obj
from graphlox.product.v32_bottleneck_corrections import (
    SWEBenchTestEvaluator,
    V32CandidateOrchestrator,
    V32OrchestratorConfig,
    V32RetrievalRefiner,
    filter_production_affected_files,
    is_test_file_path,
)
from graphlox.product.v33_engineering_campaign import (
    AdaptiveContextOrganizerV33,
    AdaptiveDepthContextPackerV33,
    AtomicPatchSafetyPipelineV33,
    PatchTestWriteModeV33,
    SWEBenchEvaluatorV33,
    StructuredMultiFilePlannerV33,
    V33CandidateOrchestrator,
    V33OrchestratorConfig,
    V33RetrievalRefiner,
)

OUT_DIR = ROOT / "experiments/research_benchmark/v33_comprehensive_audit"
CAMP_OLD = ROOT / "experiments/research_benchmark/overnight_full_campaign"
CLAUDE_DIR = ROOT / "experiments/research_benchmark/claude_sonnet_56_evaluation"
REPLAY_RAW_DIR = ROOT / "experiments/research_benchmark/v32_candidate_verification/raw_replay_outputs"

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

_RANGE_RE = re.compile(r"L(\d+)-(\d+)|lines (\d+)-(\d+)")
_LINE_NUM_PREF_RE = re.compile(r"^\s*\d+\s*\|\s?")


def extract_gold_symbol_lines(snap: Path, gold_files: list[str], gold_syms: list[str]) -> dict[str, set[int]]:
    """Exact identical gold-symbol line extractor used in v3.2 Post-Expansion Context Quality Audit."""
    out: dict[str, set[int]] = {}
    short_syms = {s.split(".")[-1].lower() for s in gold_syms if s}
    for gf in gold_files:
        p = snap / gf
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(txt)
        except SyntaxError:
            continue
        lns: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.lower() in short_syms:
                    s = getattr(node, "lineno", 1)
                    e = getattr(node, "end_lineno", s)
                    if isinstance(node, ast.ClassDef) and (e - s + 1) > 100:
                        lns.update(range(s, s + 15))
                        for item in node.body:
                            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name in (
                                "__init__", "fit", "copy", "fromstring", "register"
                            ):
                                lns.update(range(item.lineno, getattr(item, "end_lineno", item.lineno) + 1))
                    else:
                        lns.update(range(s, e + 1))
        if lns:
            out[gf] = lns
    return out


def extract_per_symbol_gold_spans(snap: Path, gold_files: list[str], gold_syms: list[str]) -> list[tuple[str, str, set[int]]]:
    """Extract executable body line sets per gold symbol to measure `target_function_completeness`."""
    spans: list[tuple[str, str, set[int]]] = []
    short_syms = {s.split(".")[-1].lower() for s in gold_syms if s}
    for gf in gold_files:
        p = snap / gf
        if not p.is_file():
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.lower() in short_syms:
                s = getattr(node, "lineno", 1)
                e = getattr(node, "end_lineno", s)
                # Exclude docstring lines so completeness measures executable function logic!
                exec_lines = set(range(s, e + 1))
                if (
                    node.body
                    and isinstance(node.body[0], ast.Expr)
                    and isinstance(getattr(node.body[0], "value", None), ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ):
                    ds = getattr(node.body[0], "lineno", s)
                    de = getattr(node.body[0], "end_lineno", ds)
                    exec_lines -= set(range(ds, de + 1))
                if exec_lines:
                    spans.append((gf, node.name, exec_lines))
    return spans


def extract_delivered_lines(rendered: str) -> dict[str, set[int]]:
    delivered: dict[str, set[int]] = {}
    cur_file = None
    for ln in rendered.splitlines():
        if ln.startswith("FILE: "):
            fp = ln[6:].split(" ")[0].strip()
            cur_file = fp
            delivered.setdefault(fp, set())
            for m in _RANGE_RE.finditer(ln):
                s = int(m.group(1) or m.group(3))
                e = int(m.group(2) or m.group(4))
                delivered[fp].update(range(s, e + 1))
        elif cur_file and ln.startswith("SOURCE (lines "):
            for m in _RANGE_RE.finditer(ln):
                s = int(m.group(1) or m.group(3))
                e = int(m.group(2) or m.group(4))
                delivered[cur_file].update(range(s, e + 1))
    return delivered


def measure_context_stage(
    rendered_ctx: str,
    selected_files: list[str],
    *,
    snap: Path,
    gold_files: list[str],
    gold_syms: list[str],
    tok: TiktokenTokenizer,
    budget_limit: int,
    tier1_symbol_count: int = 0,
    step2_prod_files: list[str] | None = None,
    full_prompt_text: str | None = None,
) -> dict[str, Any]:
    """Measure all 13 mandatory Section 4 context quality metrics on a serialized context stage."""
    gf_set = set(gold_files)
    sel_set = set(selected_files)
    ctx_tokens = tok.count_tokens(rendered_ctx)
    prompt_tokens = tok.count_tokens(full_prompt_text) if full_prompt_text is not None else ctx_tokens

    file_recall = round(len(gf_set & sel_set) / max(1, len(gf_set)), 4)
    sym_recall = round(sum(1 for s in gold_syms if s in rendered_ctx) / max(1, len(gold_syms)), 4) if gold_syms else 0.0

    gold_lines_map = extract_gold_symbol_lines(snap, gold_files, gold_syms)
    deliv_lines_map = extract_delivered_lines(rendered_ctx)
    tot_gl = sum(len(v) for v in gold_lines_map.values())
    hit_gl = sum(len(gold_lines_map[f] & deliv_lines_map.get(f, set())) for f in gold_lines_map)
    gold_line_cov = round(hit_gl / max(1, tot_gl), 4) if tot_gl else 0.0

    # Target function completeness across gold callable spans (>= 75% of executable lines present)
    per_sym_spans = extract_per_symbol_gold_spans(snap, gold_files, gold_syms)
    if per_sym_spans:
        comp_scores = [
            len(lset & deliv_lines_map.get(fp, set())) / max(1, len(lset))
            for fp, _, lset in per_sym_spans
        ]
        target_fn_completeness = round(sum(comp_scores) / len(comp_scores), 4)
    else:
        target_fn_completeness = gold_line_cov

    # Block-level token accounting: relevant prod vs irrelevant vs test vs duplicate lines
    rel_prod_tok = 0
    irrel_tok = 0
    test_tok = 0
    tot_blk_tok = 0
    dup_tok = 0
    per_gold_tok: dict[str, int] = {}
    seen_file_code_lines: set[tuple[str, str]] = set()
    expanded_symbols_seen: set[str] = set()

    cur_fp: str | None = None
    cur_lines: list[str] = []

    def _flush() -> None:
        nonlocal rel_prod_tok, irrel_tok, test_tok, tot_blk_tok, dup_tok
        if cur_fp is None:
            return
        blk_str = "\n".join(cur_lines)
        bt = tok.count_tokens(blk_str)
        tot_blk_tok += bt
        if cur_fp in gf_set:
            rel_prod_tok += bt
            per_gold_tok[cur_fp] = per_gold_tok.get(cur_fp, 0) + bt
        else:
            irrel_tok += bt
        if is_test_file_path(cur_fp) or classify_file_tier(cur_fp) == 4:
            test_tok += bt

        dup_lines_buf: list[str] = []
        for cln in cur_lines[1:]:
            if cln.startswith("SYMBOLS: "):
                for s_it in cln[9:].split(" | ")[0].split(","):
                    if s_it.strip():
                        expanded_symbols_seen.add(s_it.strip())
                continue
            if cln.startswith(("IMPORTS:", "SOURCE (")):
                continue
            norm_code = _LINE_NUM_PREF_RE.sub("", cln).strip()
            if len(norm_code) >= 10:
                key = (cur_fp, norm_code)
                if key in seen_file_code_lines:
                    dup_lines_buf.append(cln)
                else:
                    seen_file_code_lines.add(key)
        if dup_lines_buf:
            dup_tok += tok.count_tokens("\n".join(dup_lines_buf))

    for ln in rendered_ctx.splitlines():
        if ln.startswith("FILE: "):
            _flush()
            cur_fp = ln[6:].split(" ")[0].strip()
            cur_lines = [ln]
        elif cur_fp is not None:
            cur_lines.append(ln)
    _flush()

    denom_tok = max(1, tot_blk_tok)
    s2_prod = step2_prod_files or [f for f in selected_files if classify_file_tier(f) == 3]
    retained_prod = sum(1 for f in s2_prod if f in sel_set)
    step3_dropped_prod_count = max(0, len(s2_prod) - retained_prod)

    # Metric 13: Does the context actually contain the required implementation?
    # Strict deterministic criterion: 100% of gold files present AND (gold_line_coverage >= 0.45 OR sym_recall >= 0.75)
    contains_req_impl = bool(file_recall == 1.0 and (gold_line_cov >= 0.45 or sym_recall >= 0.75))

    return {
        "gold_file_recall": file_recall,
        "gold_symbol_recall": sym_recall,
        "gold_line_coverage": gold_line_cov,
        "relevant_prod_tokens": rel_prod_tok,
        "irrelevant_tokens": irrel_tok,
        "irrelevant_token_ratio": round(irrel_tok / denom_tok, 4),
        "test_code_tokens": test_tok,
        "test_code_token_ratio": round(test_tok / denom_tok, 4),
        "duplicate_tokens": dup_tok,
        "duplicate_token_ratio": round(dup_tok / denom_tok, 4),
        "context_tokens": ctx_tokens,
        "total_serialized_prompt_tokens": prompt_tokens,
        "budget_limit": budget_limit,
        "budget_compliant": (ctx_tokens <= budget_limit),
        "num_selected_files": len(sel_set),
        "selected_files": list(selected_files),
        "num_expanded_symbols": max(tier1_symbol_count, len(expanded_symbols_seen)),
        "tier1_symbol_blocks": tier1_symbol_count,
        "target_function_completeness": target_fn_completeness,
        "context_truncated_prod_files": step3_dropped_prod_count,
        "contains_required_implementation": contains_req_impl,
        "per_gold_tokens": per_gold_tok,
        "gold_files_hit": sorted(gf_set & sel_set),
        "gold_files_missed": sorted(gf_set - sel_set),
    }


def build_impl_user_prompt(ia: IssueAnalysis, target_files: list[str], target_syms: list[str], enriched_ctx: str) -> str:
    plan_summary = (
        f"Root cause: {ia.bug_summary}\n"
        f"Affected files ({len(target_files)}): {', '.join(target_files)}\n"
        f"Target symbols: {', '.join(target_syms)}\n"
        "Per-file changes:\n"
        + "\n".join(f"  - Modify {fp}" for fp in target_files)
    )
    return (
        f"## Issue Analysis\n"
        f"- Bug: {ia.bug_summary}\n"
        f"- Current: {ia.current_behavior}\n"
        f"- Expected: {ia.expected_behavior}\n\n"
        f"## Verified Implementation Plan\n{plan_summary}\n\n"
        f"## Retrieved Verbatim Repository Source\n{enriched_ctx}\n\n"
        "## Instructions\n"
        "Output exact `FILE:` / `<<<SEARCH` / `===` / `>>>END` edit block(s) implementing the plan. "
        "Make actual code changes (never copy SEARCH identically into REPLACE)."
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tok = TiktokenTokenizer()

    all_tasks = {t["task_id"]: t for t in json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())}
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())

    # Safety assertion: NEVER touch Held-Out tasks!
    allowed_ids = set(DEV5) | set(VAL5)
    for tid in allowed_ids:
        assert all_tasks[tid]["split"] in ("development", "validation"), f"Forbidden split on {tid}!"

    retrieval_and_context_results: dict[str, list[dict[str, Any]]] = {"development": [], "validation": []}
    planning_replay_results: list[dict[str, Any]] = []
    patch_safety_replay_results: list[dict[str, Any]] = []

    planner_v33 = StructuredMultiFilePlannerV33()
    patch_pipe_reject = AtomicPatchSafetyPipelineV33(PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT)
    patch_pipe_sep = AtomicPatchSafetyPipelineV33(PatchTestWriteModeV33.LOGGED_VALIDATED_SEPARATION)

    print("=== RUNNING 3-WAY OFFLINE BENCHMARK (Frozen v3.1 vs Locked v3.2 vs Candidate v3.3) ===")
    for split, task_ids in (("development", DEV5), ("validation", VAL5)):
        for tid in task_ids:
            t = all_tasks[tid]
            gt = gt_all[tid]
            snap = Path(t["snapshot_path"])
            idx_dir = CAMP_OLD / "retrieval/indexes" / tid
            gf = list(gt["expected_files_evaluation_only"])
            gf_set = set(gf)
            gs = list(gt.get("expected_symbols_evaluation_only") or [])

            crec = json.loads((CLAUDE_DIR / split / f"{tid}__claude_sonnet_56.json").read_text())
            ws_hist = crec["workflow_state"]
            ia_d = ws_hist["issue_analysis"]
            ia = IssueAnalysis(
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

            per_arm: dict[str, Any] = {}
            v33_bundle_saved = None
            v33_ret_saved = None
            v33_exp_saved = None

            for arm in ("v31", "v32", "v33"):
                exp = RepositoryExplorer(snap, state_dir=idx_dir, reuse_shared_lexical_if_present=True)
                tracemalloc.start()
                t0 = time.perf_counter()

                if arm == "v31":
                    raw_res = exp.engine.context(t["task_description"], token_budget=2600)
                    ranked_files = list(raw_res.get("ranked_files") or raw_res["selected_files"])
                    org31 = FiveTierContextOrganizer(exp)
                    bundle = org31.explore_without_dilution(
                        t["task_description"], ia, token_budget=2600, preserve_primary_budget=True
                    )
                    step2_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    _, peak_b = tracemalloc.get_traced_memory()
                    tracemalloc.stop()

                    step2_prod = [f for f in bundle.selected_files if classify_file_tier(f) == 3]
                    t_files = step2_prod[:4]
                    t_syms = list(ia.mentioned_symbols[:6])
                    tier_bundle = org31.organize_5tier_context(
                        bundle=bundle,
                        target_files=t_files,
                        target_symbols=t_syms,
                        total_budget=3700,
                        strip_prefixes=True,
                    )
                    provs = []

                elif arm == "v32":
                    ref32 = V32RetrievalRefiner(exp.engine)
                    r32_only = ref32.retrieve_context(t["task_description"], token_budget=2600)
                    ranked_files = list(r32_only["ranked_files"])
                    cfg32 = V32OrchestratorConfig(exploration_token_budget=2600, plan_expansion_budget=1100)
                    bundle = V32CandidateOrchestrator(cfg32)._explore_v32(
                        exp, t["task_description"], ia, token_budget=2600
                    )
                    step2_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    _, peak_b = tracemalloc.get_traced_memory()
                    tracemalloc.stop()

                    org32 = FiveTierContextOrganizer(exp)
                    step2_prod = [f for f in bundle.selected_files if classify_file_tier(f) == 3]
                    t_files = step2_prod[:4]
                    t_syms = list(ia.mentioned_symbols[:6])
                    tier_bundle = org32.organize_5tier_context(
                        bundle=bundle,
                        target_files=t_files,
                        target_symbols=t_syms,
                        total_budget=3700,
                        strip_prefixes=True,
                    )
                    provs = []

                else:
                    orch33 = V33CandidateOrchestrator(
                        V33OrchestratorConfig(exploration_token_budget=2600, plan_expansion_budget=1100)
                    )
                    bundle, ret_meta = orch33.explore_v33(
                        exp, t["task_description"], ia, token_budget=2600
                    )
                    ranked_files = list(ret_meta["ranked_files"])
                    step2_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    _, peak_b = tracemalloc.get_traced_memory()
                    tracemalloc.stop()

                    org33 = AdaptiveContextOrganizerV33(exp)
                    step2_prod = [f for f in bundle.selected_files if classify_file_tier(f) == 3]
                    t_files = step2_prod[:4]
                    t_syms = list(ia.mentioned_symbols[:6])
                    tier_bundle = org33.organize_5tier_context_v33(
                        bundle=bundle,
                        target_files=t_files,
                        target_symbols=t_syms,
                        ast_target_symbols=ret_meta["ast_target_symbols"],
                        query_terms=ret_meta["query_terms"],
                        total_budget=3700,
                        strip_prefixes=True,
                    )
                    provs = ret_meta["provenances"]
                    v33_bundle_saved = bundle
                    v33_ret_saved = ret_meta
                    v33_exp_saved = exp

                gold_ranks = {
                    g: (ranked_files.index(g) + 1 if g in ranked_files else None)
                    for g in gf
                }
                ranked_rec = round(sum(1 for g in gf if gold_ranks[g] is not None) / max(1, len(gf)), 4)
                best_rank = min((r for r in gold_ranks.values() if r is not None), default=None)
                mrr = round(1.0 / best_rank, 4) if best_rank is not None else 0.0

                s2_metrics = measure_context_stage(
                    bundle.rendered_context,
                    bundle.selected_files,
                    snap=snap,
                    gold_files=gf,
                    gold_syms=gs,
                    tok=tok,
                    budget_limit=2600,
                )
                full_user_prompt = build_impl_user_prompt(ia, t_files, t_syms, tier_bundle.rendered_context)
                final_metrics = measure_context_stage(
                    tier_bundle.rendered_context,
                    tier_bundle.selected_files,
                    snap=snap,
                    gold_files=gf,
                    gold_syms=gs,
                    tok=tok,
                    budget_limit=3700,
                    tier1_symbol_count=tier_bundle.target_symbol_count,
                    step2_prod_files=step2_prod,
                    full_prompt_text=full_user_prompt,
                )
                assert s2_metrics["budget_compliant"], f"{arm} Step 2 exceeded 2600 on {tid}"
                assert final_metrics["budget_compliant"], f"{arm} Step 3 exceeded 3700 on {tid}"

                per_arm[arm] = {
                    "retrieval": {
                        "ranked_recall": ranked_rec,
                        "mrr": mrr,
                        "gold_ranks": gold_ranks,
                        "latency_ms": step2_ms,
                        "peak_mem_mib": round(peak_b / (1024 * 1024), 2),
                        "provenances_count": len(provs),
                        "provenances": provs[:12],
                    },
                    "step2_packing": s2_metrics,
                    "step3_tier_tokens": tier_bundle.tier_tokens,
                    "step3_tier_files": tier_bundle.tier_files,
                    "final_prompt": final_metrics,
                }

            retrieval_and_context_results[split].append({
                "task_id": tid,
                "gold_files": gf,
                "gold_symbols": gs,
                "v31": per_arm["v31"],
                "v32": per_arm["v32"],
                "v33": per_arm["v33"],
            })

            f31 = per_arm["v31"]["final_prompt"]
            f32 = per_arm["v32"]["final_prompt"]
            f33 = per_arm["v33"]["final_prompt"]
            print(
                f"{split[:3].upper()} | {tid:32s} | "
                f"FRec {f31['gold_file_recall']:.2f}/{f32['gold_file_recall']:.2f}/{f33['gold_file_recall']:.2f} | "
                f"Sym {f31['gold_symbol_recall']:.2f}/{f32['gold_symbol_recall']:.2f}/{f33['gold_symbol_recall']:.2f} | "
                f"GLine {f31['gold_line_coverage']:.2f}/{f32['gold_line_coverage']:.2f}/{f33['gold_line_coverage']:.2f} | "
                f"RelTok {f31['relevant_prod_tokens']:4d}/{f32['relevant_prod_tokens']:4d}/{f33['relevant_prod_tokens']:4d} | "
                f"Irrel {f31['irrelevant_token_ratio']:.2f}/{f32['irrelevant_token_ratio']:.2f}/{f33['irrelevant_token_ratio']:.2f}"
            )

            # --- Section 5: Planning Audit (Historical Plan Record + Offline Deterministic v3.3 Plan) ---
            hist_plan = ws_hist.get("plan", {})
            v31_planned = list(hist_plan.get("verified_existing_files") or hist_plan.get("files_to_modify") or [])
            v32_prod, v32_tests = filter_production_affected_files(v31_planned, hist_plan.get("targeted_tests"))

            assert v33_bundle_saved is not None and v33_ret_saved is not None and v33_exp_saved is not None
            v33_det_plan, _ = planner_v33.plan(
                issue_description=t["task_description"],
                analysis=ia,
                bundle=v33_bundle_saved,
                explorer=v33_exp_saved,
                provenances=v33_ret_saved["provenance_objects"],
                llm_call=None,
            )
            v33_planned = list(v33_det_plan.base_plan.verified_existing_files)

            def _prec_rec(p_files: list[str]) -> tuple[float, float]:
                ps = set(p_files)
                prec = round(len(ps & gf_set) / max(1, len(ps)), 4) if ps else 0.0
                rec = round(len(ps & gf_set) / max(1, len(gf_set)), 4)
                return prec, rec

            p31_pr, p31_rc = _prec_rec(v31_planned)
            p32_pr, p32_rc = _prec_rec(v32_prod)
            p33_pr, p33_rc = _prec_rec(v33_planned)

            planning_replay_results.append({
                "task_id": tid,
                "split": split,
                "gold_files": gf,
                "historical_v31_parse_ok": bool(hist_plan.get("parse_ok")),
                "historical_v31_planned": v31_planned,
                "historical_v31_precision": p31_pr,
                "historical_v31_recall": p31_rc,
                "historical_v31_attempts": len(ws_hist.get("attempts", [])),
                "v32_filtered_planned": v32_prod,
                "v32_precision": p32_pr,
                "v32_recall": p32_rc,
                "v32_tests_separated": [f for f in v31_planned if f not in v32_prod],
                "v33_offline_plan_status": v33_det_plan.plan_status.value,
                "v33_offline_planned": v33_planned,
                "v33_offline_companion_files": list(v33_det_plan.companion_files),
                "v33_offline_precision": p33_pr,
                "v33_offline_recall": p33_rc,
                "v33_dependency_explanations": list(v33_det_plan.dependency_explanations[:6]),
                "v33_incompleteness_warnings": list(v33_det_plan.incompleteness_warnings),
            })

            # --- Section 6: Patch Safety Replay on Saved Historical Claude Best Attempt ---
            best_idx = ws_hist.get("best_attempt_index")
            attempts = ws_hist.get("attempts") or []
            best_att = attempts[best_idx] if (best_idx is not None and 0 <= best_idx < len(attempts)) else (attempts[-1] if attempts else {})
            raw_out = best_att.get("raw_response", "")
            saved_patch = ws_hist.get("best_patch") or best_att.get("patch_text") or ""

            aud_rej = patch_pipe_reject.evaluate_and_apply(
                snapshot_root=snap,
                raw_model_output=raw_out,
                compiled_or_extracted_diff=saved_patch,
                issue_description=t["task_description"],
                apply_in_place=False,
            )
            aud_sep = patch_pipe_sep.evaluate_and_apply(
                snapshot_root=snap,
                raw_model_output=raw_out,
                compiled_or_extracted_diff=saved_patch,
                issue_description=t["task_description"],
                apply_in_place=False,
            )
            patch_safety_replay_results.append({
                "task_id": tid,
                "split": split,
                "production_only_reject_audit": aud_rej.to_dict(),
                "logged_validated_separation_audit": aud_sep.to_dict(),
            })

    # --- Section 7: Evaluator Audit Replay on Saved Raw Docker Outputs ---
    evaluator_replay_results: dict[str, Any] = {}
    ev32 = SWEBenchTestEvaluator()
    ev33 = SWEBenchEvaluatorV33()

    replay_tasks = [
        "astropy__astropy-8707",
        "django__django-13512",
        "psf__requests-1766",
        "pydata__xarray-3993",
        "scikit-learn__scikit-learn-10297",
    ]
    v32_replay_meta = json.loads(
        (ROOT / "experiments/research_benchmark/v32_candidate_verification/v32_harness_replay_results.json").read_text()
    )

    for rtid in replay_tasks:
        f2p = gt_all[rtid]["fail_to_pass_tests"]
        base_log_p = REPLAY_RAW_DIR / f"{rtid}__base.log"
        pat_log_p = REPLAY_RAW_DIR / f"{rtid}__patched.log"
        if not pat_log_p.is_file():
            # Check alternate naming in raw_replay_outputs
            cands_p = sorted(REPLAY_RAW_DIR.glob(f"{rtid}*patch*"))
            if cands_p:
                pat_log_p = cands_p[0]
        base_txt = base_log_p.read_text(encoding="utf-8", errors="replace") if base_log_p.is_file() else None
        pat_txt = pat_log_p.read_text(encoding="utf-8", errors="replace") if pat_log_p.is_file() else ""
        pat_rc = int(v32_replay_meta[rtid]["patched_exit_code"])

        res32 = ev32.evaluate_outputs(
            fail_to_pass_tests=f2p,
            patched_output=pat_txt,
            patched_exit_code=pat_rc,
            base_output=base_txt,
            official_test_patch_applied=True,
        )
        res33 = ev33.evaluate_outputs(
            fail_to_pass_tests=f2p,
            patched_output=pat_txt,
            patched_exit_code=pat_rc,
            base_output=base_txt,
            model_patch_applied=True,
            official_test_patch_applied=True,
        )
        evaluator_replay_results[rtid] = {
            "v31_exit_code_verdict": (pat_rc == 0),
            "v32_evaluator": res32.to_dict(),
            "v33_evaluator": res33.to_dict(),
        }

    # Compute split-level aggregate summaries
    aggregates: dict[str, dict[str, Any]] = {"development": {}, "validation": {}}
    metric_keys = [
        "gold_file_recall",
        "gold_symbol_recall",
        "gold_line_coverage",
        "relevant_prod_tokens",
        "irrelevant_token_ratio",
        "test_code_token_ratio",
        "duplicate_token_ratio",
        "context_tokens",
        "total_serialized_prompt_tokens",
        "num_selected_files",
        "num_expanded_symbols",
        "target_function_completeness",
        "context_truncated_prod_files",
    ]
    for split in ("development", "validation"):
        rows = retrieval_and_context_results[split]
        for arm in ("v31", "v32", "v33"):
            n = len(rows)
            aggregates[split][arm] = {
                "ranked_recall": round(sum(r[arm]["retrieval"]["ranked_recall"] for r in rows) / n, 4),
                "mrr": round(sum(r[arm]["retrieval"]["mrr"] for r in rows) / n, 4),
                "latency_ms": round(sum(r[arm]["retrieval"]["latency_ms"] for r in rows) / n, 1),
                "peak_mem_mib": round(max(r[arm]["retrieval"]["peak_mem_mib"] for r in rows), 2),
                "step2_gold_file_recall": round(sum(r[arm]["step2_packing"]["gold_file_recall"] for r in rows) / n, 4),
                "step2_gold_line_coverage": round(sum(r[arm]["step2_packing"]["gold_line_coverage"] for r in rows) / n, 4),
                "step2_tokens": round(sum(r[arm]["step2_packing"]["context_tokens"] for r in rows) / n, 1),
                "final_prompt": {
                    mk: round(sum(r[arm]["final_prompt"][mk] for r in rows) / n, 4)
                    for mk in metric_keys
                },
                "final_contains_required_impl_count": sum(
                    1 for r in rows if r[arm]["final_prompt"]["contains_required_implementation"]
                ),
                "all_budgets_compliant": all(
                    r[arm]["step2_packing"]["budget_compliant"] and r[arm]["final_prompt"]["budget_compliant"]
                    for r in rows
                ),
            }

    print("\n=== AGGREGATE FINAL PROMPT SUMMARY (Step 2 [2600] -> Step 3 [3700]) ===")
    for split in ("development", "validation"):
        for arm in ("v31", "v32", "v33"):
            a = aggregates[split][arm]
            fp = a["final_prompt"]
            print(
                f"{split:11s} | {arm} | RankRec={a['ranked_recall']:.3f} MRR={a['mrr']:.3f} "
                f"S2_FRec={a['step2_gold_file_recall']:.3f} -> Final_FRec={fp['gold_file_recall']:.3f} "
                f"Sym={fp['gold_symbol_recall']:.3f} GLine={fp['gold_line_coverage']:.3f} "
                f"FnComp={fp['target_function_completeness']:.3f} RelTok={fp['relevant_prod_tokens']:.0f} "
                f"Irrel={fp['irrelevant_token_ratio']:.3f} TestRat={fp['test_code_token_ratio']:.3f} "
                f"DupRat={fp['duplicate_token_ratio']:.3f} CtxTok={fp['context_tokens']:.0f} "
                f"ImplOK={a['final_contains_required_impl_count']}/5"
            )

    (OUT_DIR / "v33_3way_retrieval_and_context_raw.json").write_text(
        json.dumps({"aggregates": aggregates, "tasks": retrieval_and_context_results}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "v33_planning_audit_raw.json").write_text(
        json.dumps(planning_replay_results, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "v33_patch_safety_audit_raw.json").write_text(
        json.dumps(patch_safety_replay_results, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "v33_evaluator_audit_raw.json").write_text(
        json.dumps(evaluator_replay_results, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("\nSaved all 4 raw JSON evidence artifacts in:", OUT_DIR)


if __name__ == "__main__":
    main()
