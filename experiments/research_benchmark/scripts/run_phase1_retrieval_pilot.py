"""Phase 1 Retrieval-Only Pilot (10 Django Tasks x 2 Conditions x 5 Budgets = 100 Runs)
+ 1-Task End-to-End Ollama Pipeline Validation.
"""

from __future__ import annotations

import csv
import json
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Ensure scripts directory is importable
SCRIPTS_DIR = Path(__file__).resolve().parent
BENCH_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from bm25_baseline import ConventionalBM25Retriever
from graphlox_runner import GraphLoxV26Runner
from ollama_eval_runner import randomized_condition_order, run_single_ollama_eval

BUDGETS = (500, 1000, 2000, 4000, 8000)


def _norm_sym(sym: str) -> str:
    return sym.split(".")[-1].split("::")[-1].strip().lower()


def _evaluate_retrieval(result: dict[str, Any], gt: dict[str, Any]) -> dict[str, Any]:
    gold_files = set(gt["expected_files_evaluation_only"])
    ret_files = set(result["selected_files"])

    tp_files = sorted(gold_files & ret_files)
    missed_files = sorted(gold_files - ret_files)
    irrel_files = sorted(ret_files - gold_files)

    f_prec = len(tp_files) / len(ret_files) if ret_files else 0.0
    f_rec = len(tp_files) / len(gold_files) if gold_files else 0.0
    f_f1 = (2 * f_prec * f_rec / (f_prec + f_rec)) if (f_prec + f_rec) > 0 else 0.0

    # Symbol recall: check if gold symbol names appear in retrieved symbol names or rendered code
    gold_syms = list(gt.get("expected_symbols_evaluation_only") or [])
    ret_text_low = (result.get("rendered_context") or "").lower()
    ret_sym_names = {_norm_sym(str(s.get("qualified_name", ""))) for s in result.get("selected_snippets", [])}
    hit_syms = []
    for gs in gold_syms:
        short = _norm_sym(gs)
        if short and (short in ret_sym_names or f"def {short}(" in ret_text_low or f"class {short}" in ret_text_low):
            hit_syms.append(gs)
    sym_rec = len(hit_syms) / len(gold_syms) if gold_syms else 0.0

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
        "symbol_recall": round(sym_rec, 4),
        "budget_compliant": result["tokens_used"] <= result["token_budget"],
    }


def main() -> None:
    t_all = time.perf_counter()
    public_tasks = json.loads((BENCH_DIR / "tasks" / "tasks_public.json").read_text(encoding="utf-8"))
    ground_truth = json.loads((BENCH_DIR / "datasets" / "ground_truth_eval_only.json").read_text(encoding="utf-8"))

    raw_root = BENCH_DIR / "retrieval" / "raw"
    idx_root = BENCH_DIR / "retrieval" / "indexes"
    raw_root.mkdir(parents=True, exist_ok=True)
    idx_root.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    validation_contexts: dict[str, dict[str, Any]] = {}

    for idx, task in enumerate(public_tasks, start=1):
        tid = task["task_id"]
        snap = Path(task["snapshot_path"])
        desc = task["task_description"]
        gt = ground_truth[tid]
        print(f"[{idx}/10] Indexing {tid} ...", flush=True)

        # Build Condition A (BM25) and Condition B (GraphLox v2.6) once per task snapshot
        bm25 = ConventionalBM25Retriever(snap)
        bm25_idx_ms = bm25.build_index()

        glox = GraphLoxV26Runner(snap, index_cache_dir=idx_root / tid)
        glox_idx_ms = glox.build_index()
        print(f"        Index ms -> BM25: {bm25_idx_ms:.1f} ms | GraphLox v2.6: {glox_idx_ms:.1f} ms", flush=True)

        task_raw_dir = raw_root / tid
        task_raw_dir.mkdir(parents=True, exist_ok=True)

        for budget in BUDGETS:
            for cond_name, runner in (("A_bm25_baseline", bm25), ("B_graphlox_v26", glox)):
                res = runner.retrieve(desc, token_budget=budget)
                ev = _evaluate_retrieval(res, gt)

                raw_record = {
                    "run_id": f"{tid}__{cond_name}__b{budget}",
                    "timestamp_utc": datetime.now(UTC).isoformat(),
                    "task_id": tid,
                    "condition": cond_name,
                    "token_budget": budget,
                    "retrieval": res,
                    "evaluation": ev,
                }
                (task_raw_dir / f"{cond_name}_b{budget}.json").write_text(
                    json.dumps(raw_record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )

                if idx == 1 and budget == 2000:
                    validation_contexts[cond_name] = res

                rows.append({
                    "task_id": tid,
                    "condition": cond_name,
                    "token_budget": budget,
                    "tokens_used": res["tokens_used"],
                    "budget_compliant": ev["budget_compliant"],
                    "index_ms": res["index_ms"],
                    "query_ms": res["query_ms"],
                    "gold_file_count": ev["gold_file_count"],
                    "retrieved_file_count": ev["retrieved_file_count"],
                    "relevant_files_hit": len(ev["relevant_files_retrieved"]),
                    "irrelevant_files_count": len(ev["irrelevant_files_included"]),
                    "file_precision": ev["file_precision"],
                    "file_recall": ev["file_recall"],
                    "file_f1": ev["file_f1"],
                    "gold_symbol_count": ev["gold_symbol_count"],
                    "symbol_hits": ev["symbol_hits"],
                    "symbol_recall": ev["symbol_recall"],
                })

    # Save CSV
    csv_path = BENCH_DIR / "metrics" / "retrieval_pilot_runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Aggregate summary by (condition, budget)
    agg: dict[str, dict[str, Any]] = defaultdict(dict)
    for cond in ("A_bm25_baseline", "B_graphlox_v26"):
        for budget in BUDGETS:
            sub = [r for r in rows if r["condition"] == cond and r["token_budget"] == budget]
            n = len(sub)
            agg[cond][str(budget)] = {
                "n_tasks": n,
                "mean_tokens_used": round(sum(r["tokens_used"] for r in sub) / n, 1),
                "budget_compliance_rate": round(sum(1 for r in sub if r["budget_compliant"]) / n, 4),
                "mean_file_precision": round(sum(r["file_precision"] for r in sub) / n, 4),
                "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
                "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
                "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
                "mean_irrelevant_files": round(sum(r["irrelevant_files_count"] for r in sub) / n, 2),
                "mean_index_ms": round(sum(r["index_ms"] for r in sub) / n, 1),
                "mean_query_ms": round(sum(r["query_ms"] for r in sub) / n, 1),
            }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "by_condition_and_budget": dict(agg),
    }
    (BENCH_DIR / "metrics" / "retrieval_pilot_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Retrieval pilot complete: {len(rows)} runs in {summary['elapsed_s']}s", flush=True)

    # 1-Task End-to-End Ollama Pipeline Validation (Task #1 at 2000-token budget, randomized A/B order)
    t1 = public_tasks[0]
    order = randomized_condition_order(t1["task_id"], seed=42)
    print(f"\nRunning 1-task Ollama pipeline validation on {t1['task_id']} (order={order}) ...", flush=True)
    val_runs = []
    for cond in order:
        c_res = validation_contexts[cond]
        out = run_single_ollama_eval(
            task_id=t1["task_id"],
            condition=cond,
            snapshot_path=Path(t1["snapshot_path"]),
            task_description=t1["task_description"],
            rendered_context=c_res["rendered_context"],
            context_tokens=c_res["tokens_used"],
            timeout_s=300,
        )
        print(
            f"  {cond}: class={out.get('classification', out.get('status'))} | "
            f"prompt_tok={out.get('prompt_eval_count')} | out_tok={out.get('eval_count')} | "
            f"wall={out.get('wall_elapsed_s', out.get('elapsed_s'))}s",
            flush=True,
        )
        val_runs.append(out)

    (BENCH_DIR / "model_runs" / "pipeline_validation_1task.json").write_text(
        json.dumps({"task_id": t1["task_id"], "budget": 2000, "order": list(order), "runs": val_runs}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("ALL PHASE 1 RUNS COMPLETE.", flush=True)


if __name__ == "__main__":
    main()
