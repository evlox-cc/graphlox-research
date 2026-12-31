"""150-Run Retrieval Comparison (BM25 vs v2.6 vs v2.7) + 5-Variant Isolated Ablations.

Preserves all Phase 1 raw records untouched. Loads Phase 1 BM25 and v2.6 runs directly
from `experiments/research_benchmark/retrieval/raw/` and executes unmodified GraphLox v2.7
(`HybridRepoIntelligenceEngine`) on the exact same 10 frozen Django tasks and 5 budgets
(500, 1000, 2000, 4000, 8000), saving all v2.7 raw outputs, metrics, failure
decompositions, and ablations under `experiments/research_benchmark/v27/`.
"""

from __future__ import annotations

import csv
import json
import resource
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridConfig, HybridRepoIntelligenceEngine

BENCH_DIR = Path("experiments/research_benchmark")
V27_DIR = BENCH_DIR / "v27"
BUDGETS = (500, 1000, 2000, 4000, 8000)


def _norm_sym(sym: str) -> str:
    return sym.split(".")[-1].split("::")[-1].strip().lower()


def _evaluate(res: dict[str, Any], gt: dict[str, Any]) -> dict[str, Any]:
    gold_files = set(gt["expected_files_evaluation_only"])
    ret_files = set(res["selected_files"])
    tp_files = sorted(gold_files & ret_files)
    missed_files = sorted(gold_files - ret_files)
    irrel_files = sorted(ret_files - gold_files)

    f_prec = len(tp_files) / len(ret_files) if ret_files else 0.0
    f_rec = len(tp_files) / len(gold_files) if gold_files else 0.0
    f_f1 = (2 * f_prec * f_rec / (f_prec + f_rec)) if (f_prec + f_rec) > 0 else 0.0

    gold_syms = list(gt.get("expected_symbols_evaluation_only") or [])
    ret_txt_low = (res.get("rendered_context") or "").lower()
    ret_sym_names = {_norm_sym(str(s.get("qualified_name", ""))) for s in res.get("selected_snippets", [])}
    hit_syms = []
    for gs in gold_syms:
        short = _norm_sym(gs)
        if short and (short in ret_sym_names or f"def {short}(" in ret_txt_low or f"class {short}" in ret_txt_low):
            hit_syms.append(gs)
    sym_rec = len(hit_syms) / len(gold_syms) if gold_syms else 0.0
    sym_prec = len(hit_syms) / max(1, len(ret_sym_names)) if ret_sym_names else 0.0
    sym_f1 = (2 * sym_prec * sym_rec / (sym_prec + sym_rec)) if (sym_prec + sym_rec) > 0 else 0.0

    snips = res.get("selected_snippets", [])
    avg_lines = (
        sum((int(s.get("context_end_line", s.get("end_line", 1))) - int(s.get("context_start_line", s.get("start_line", 1))) + 1) for s in snips)
        / max(1, len(snips))
    ) if snips else 0.0

    return {
        "gold_file_count": len(gold_files),
        "retrieved_file_count": len(ret_files),
        "relevant_files_retrieved": tp_files,
        "relevant_files_missed": missed_files,
        "irrelevant_files_included": irrel_files,
        "file_precision": round(f_prec, 4),
        "file_recall": round(f_rec, 4),
        "file_f1": round(f_f1, 4),
        "gold_symbol_count": len(gold_syms),
        "symbol_hits": len(hit_syms),
        "symbol_precision": round(sym_prec, 4),
        "symbol_recall": round(sym_rec, 4),
        "symbol_f1": round(sym_f1, 4),
        "avg_snippet_lines": round(avg_lines, 1),
        "budget_compliant": res["tokens_used"] <= res["token_budget"],
    }


def main() -> None:
    t_all = time.perf_counter()
    tasks = json.loads((BENCH_DIR / "tasks/tasks_public.json").read_text(encoding="utf-8"))
    gt_all = json.loads((BENCH_DIR / "datasets/ground_truth_eval_only.json").read_text(encoding="utf-8"))

    v27_raw_root = V27_DIR / "retrieval/raw"
    v27_idx_root = V27_DIR / "retrieval/indexes"
    v27_raw_root.mkdir(parents=True, exist_ok=True)
    v27_idx_root.mkdir(parents=True, exist_ok=True)

    rows_150: list[dict[str, Any]] = []
    v27_decomp_2k: list[dict[str, Any]] = []
    ablation_rows: list[dict[str, Any]] = []

    ablation_variants: list[tuple[str, HybridConfig]] = [
        ("v27_full", HybridConfig()),
        ("v27_no_graph", HybridConfig(enable_graph_expansion=False)),
        ("v27_no_literals", HybridConfig(enable_literals=False)),
        ("v27_no_evidence_weight", HybridConfig(enable_evidence_weighting=False)),
        ("v27_no_diversity", HybridConfig(enable_diversity_packing=False)),
    ]

    for idx, task in enumerate(tasks, start=1):
        tid = task["task_id"]
        snap = Path(task["snapshot_path"])
        desc = task["task_description"]
        gt = gt_all[tid]

        # Build v2.7 index in isolated directory (zero mutation to snapshots or Phase 1 indexes!)
        idx_dir = v27_idx_root / tid
        eng27 = HybridRepoIntelligenceEngine(snap, state_dir=idx_dir)
        t_idx0 = time.perf_counter()
        sync_res = eng27.index(force_full=True)
        idx_ms = (time.perf_counter() - t_idx0) * 1000.0
        assert sync_res.integrity_errors == (), f"Integrity errors on {tid}: {sync_res.integrity_errors}"

        # Use a cold-instance engine for queries to verify lazy SQLite query performance & RAM!
        eng27_lazy = HybridRepoIntelligenceEngine(snap, state_dir=idx_dir)
        task_raw_dir = v27_raw_root / tid
        task_raw_dir.mkdir(parents=True, exist_ok=True)

        print(f"[{idx}/10] {tid} | v2.7 cold index={idx_ms:.1f} ms | units={eng27_lazy.lexical_store.get_meta().get('n_units')}", flush=True)

        for budget in BUDGETS:
            # 1. Load preserved Phase 1 BM25 and v2.6 records directly (never overwrite!)
            for cond in ("A_bm25_baseline", "B_graphlox_v26"):
                p1_rec = json.loads((BENCH_DIR / "retrieval/raw" / tid / f"{cond}_b{budget}.json").read_text(encoding="utf-8"))
                ret = p1_rec["retrieval"]
                ev = _evaluate(ret, gt)
                rows_150.append({
                    "task_id": tid,
                    "condition": cond,
                    "token_budget": budget,
                    "tokens_used": ret["tokens_used"],
                    "budget_compliant": ev["budget_compliant"],
                    "index_ms": ret["index_ms"],
                    "query_ms": ret["query_ms"],
                    "gold_file_count": ev["gold_file_count"],
                    "retrieved_file_count": ev["retrieved_file_count"],
                    "relevant_files_hit": len(ev["relevant_files_retrieved"]),
                    "irrelevant_files_count": len(ev["irrelevant_files_included"]),
                    "file_precision": ev["file_precision"],
                    "file_recall": ev["file_recall"],
                    "file_f1": ev["file_f1"],
                    "gold_symbol_count": ev["gold_symbol_count"],
                    "symbol_hits": ev["symbol_hits"],
                    "symbol_precision": ev["symbol_precision"],
                    "symbol_recall": ev["symbol_recall"],
                    "symbol_f1": ev["symbol_f1"],
                    "avg_snippet_lines": ev["avg_snippet_lines"],
                })

            # 2. Run Condition C: GraphLox v2.7 (lazy SQLite path)
            t_q0 = time.perf_counter()
            ctx27 = eng27_lazy.context(desc, token_budget=budget)
            q_ms = (time.perf_counter() - t_q0) * 1000.0
            assert eng27_lazy._graph is None, "v2.7 context() must remain lazy without loading full RepoGraph!"

            ret27 = {
                "condition": "C_graphlox_v27",
                "version": HYBRID_ENGINE_VERSION,
                "contract_version": ctx27["contract_version"],
                "token_budget": budget,
                "tokens_used": ctx27["tokens_used"],
                "index_ms": round(idx_ms, 2),
                "query_ms": round(q_ms, 2),
                "selected_files": ctx27["selected_files"],
                "selected_snippets": ctx27["selected_snippets"],
                "relationships_count": len(ctx27["relationships"]),
                "freshness": ctx27["freshness"],
                "diagnostics": ctx27["diagnostics"],
                "rendered_context": ctx27["rendered_context"],
            }
            ev27 = _evaluate(ret27, gt)
            (task_raw_dir / f"C_graphlox_v27_b{budget}.json").write_text(
                json.dumps({
                    "run_id": f"{tid}__C_graphlox_v27__b{budget}",
                    "timestamp_utc": datetime.now(UTC).isoformat(),
                    "task_id": tid,
                    "condition": "C_graphlox_v27",
                    "token_budget": budget,
                    "retrieval": ret27,
                    "evaluation": ev27,
                }, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            rows_150.append({
                "task_id": tid,
                "condition": "C_graphlox_v27",
                "token_budget": budget,
                "tokens_used": ret27["tokens_used"],
                "budget_compliant": ev27["budget_compliant"],
                "index_ms": ret27["index_ms"],
                "query_ms": ret27["query_ms"],
                "gold_file_count": ev27["gold_file_count"],
                "retrieved_file_count": ev27["retrieved_file_count"],
                "relevant_files_hit": len(ev27["relevant_files_retrieved"]),
                "irrelevant_files_count": len(ev27["irrelevant_files_included"]),
                "file_precision": ev27["file_precision"],
                "file_recall": ev27["file_recall"],
                "file_f1": ev27["file_f1"],
                "gold_symbol_count": ev27["gold_symbol_count"],
                "symbol_hits": ev27["symbol_hits"],
                "symbol_precision": ev27["symbol_precision"],
                "symbol_recall": ev27["symbol_recall"],
                "symbol_f1": ev27["symbol_f1"],
                "avg_snippet_lines": ev27["avg_snippet_lines"],
            })

            if budget == 2000:
                top_cands = ctx27["diagnostics"]["top_ranked_candidates"]
                top_cand_files = {c["file_path"] for c in top_cands}
                ret_txt_low = ctx27["rendered_context"].lower()
                for gf in gt["expected_files_evaluation_only"]:
                    if gf in set(ret27["selected_files"]):
                        sym_hit = any(_norm_sym(gs) in ret_txt_low for gs in gt["expected_symbols_evaluation_only"])
                        cat = "HIT_WITH_SYMBOL" if sym_hit else "EXTRACTION_PARTIAL_OR_WRONG_SPAN"
                    elif gf in top_cand_files:
                        cat = "BUDGET_TRUNCATION"
                    else:
                        cat = "RANKING_OR_DISCOVERY_MISS"
                    v27_decomp_2k.append({"task_id": tid, "gold_file": gf, "cat_2k": cat})

        # 3. Run 5-variant isolated ablations at 2000 and 4000 budgets
        for budget in (2000, 4000):
            for vname, cfg in ablation_variants:
                t_a0 = time.perf_counter()
                actx = eng27_lazy.context(desc, token_budget=budget, config_override=cfg)
                a_ms = (time.perf_counter() - t_a0) * 1000.0
                aev = _evaluate(actx, gt)
                ablation_rows.append({
                    "task_id": tid,
                    "variant": vname,
                    "token_budget": budget,
                    "tokens_used": actx["tokens_used"],
                    "query_ms": round(a_ms, 2),
                    "file_precision": aev["file_precision"],
                    "file_recall": aev["file_recall"],
                    "file_f1": aev["file_f1"],
                    "symbol_recall": aev["symbol_recall"],
                    "irrelevant_files": len(aev["irrelevant_files_included"]),
                })

    # Write 150-run CSV
    csv_150 = V27_DIR / "metrics/retrieval_150_runs.csv"
    with csv_150.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_150[0].keys()))
        w.writeheader()
        w.writerows(rows_150)

    # Aggregate 150-run summary
    agg: dict[str, dict[str, Any]] = defaultdict(dict)
    for cond in ("A_bm25_baseline", "B_graphlox_v26", "C_graphlox_v27"):
        for budget in BUDGETS:
            sub = [r for r in rows_150 if r["condition"] == cond and r["token_budget"] == budget]
            n = len(sub)
            agg[cond][str(budget)] = {
                "n_tasks": n,
                "mean_tokens_used": round(sum(r["tokens_used"] for r in sub) / n, 1),
                "budget_compliance_rate": round(sum(1 for r in sub if r["budget_compliant"]) / n, 4),
                "mean_file_precision": round(sum(r["file_precision"] for r in sub) / n, 4),
                "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
                "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
                "mean_symbol_precision": round(sum(r["symbol_precision"] for r in sub) / n, 4),
                "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
                "mean_symbol_f1": round(sum(r["symbol_f1"] for r in sub) / n, 4),
                "mean_irrelevant_files": round(sum(r["irrelevant_files_count"] for r in sub) / n, 2),
                "mean_snippet_lines": round(sum(r["avg_snippet_lines"] for r in sub) / n, 1),
                "mean_index_ms": round(sum(r["index_ms"] for r in sub) / n, 1),
                "mean_query_ms": round(sum(r["query_ms"] for r in sub) / n, 1),
            }

    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)
    summary_150 = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "total_runs": len(rows_150),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "peak_rss_mb": round(rss_mb, 1),
        "v27_failure_decomposition_2k": dict(Counter(r["cat_2k"] for r in v27_decomp_2k)),
        "by_condition_and_budget": dict(agg),
    }
    (V27_DIR / "metrics/retrieval_150_summary.json").write_text(
        json.dumps(summary_150, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # Write Ablation CSV & Summary
    abl_csv = V27_DIR / "ablations/ablation_runs.csv"
    with abl_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ablation_rows[0].keys()))
        w.writeheader()
        w.writerows(ablation_rows)

    abl_agg: dict[str, dict[str, Any]] = defaultdict(dict)
    for vname, _ in ablation_variants:
        for budget in (2000, 4000):
            sub = [r for r in ablation_rows if r["variant"] == vname and r["token_budget"] == budget]
            n = len(sub)
            abl_agg[vname][str(budget)] = {
                "mean_file_precision": round(sum(r["file_precision"] for r in sub) / n, 4),
                "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
                "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
                "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
                "mean_irrelevant_files": round(sum(r["irrelevant_files"] for r in sub) / n, 2),
                "mean_query_ms": round(sum(r["query_ms"] for r in sub) / n, 1),
            }
    (V27_DIR / "ablations/ablation_results.json").write_text(
        json.dumps({"by_variant_and_budget": dict(abl_agg)}, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(f"\n=== 150-RUN BENCHMARK + ABLATIONS COMPLETE in {summary_150['elapsed_s']}s (peak RSS={rss_mb:.1f} MB) ===")
    for b in BUDGETS:
        a = agg["A_bm25_baseline"][str(b)]
        v6 = agg["B_graphlox_v26"][str(b)]
        v7 = agg["C_graphlox_v27"][str(b)]
        print(
            f"Budget {b:4d} | "
            f"Recall: BM25={a['mean_file_recall']*100:5.1f}% v2.6={v6['mean_file_recall']*100:5.1f}% v2.7={v7['mean_file_recall']*100:5.1f}% | "
            f"F1: BM25={a['mean_file_f1']:.3f} v2.6={v6['mean_file_f1']:.3f} v2.7={v7['mean_file_f1']:.3f} | "
            f"SymRec: BM25={a['mean_symbol_recall']*100:4.1f}% v2.6={v6['mean_symbol_recall']*100:4.1f}% v2.7={v7['mean_symbol_recall']*100:4.1f}% | "
            f"Qms: BM25={a['mean_query_ms']:5.1f} v2.6={v6['mean_query_ms']:6.1f} v2.7={v7['mean_query_ms']:5.1f}"
        )


if __name__ == "__main__":
    main()
