"""Part 9 — 30-Run Paired Model-Assisted Evaluation: BM25 vs GraphLox v2.6 vs GraphLox v2.7.

Uses local Ollama `qwen2.5-coder:7b` (`Q4_K_M`, pinned digest `dae161e27b0e...`),
identical prompts, temperature=0, top_p=1, seed=42, num_ctx=8192, num_predict=2048,
2,000-token retrieval budget, verified Ollama warmup before every task pair/triple,
seeded 3-way randomized execution order per task, isolated git worktrees, and official
SWE-bench Docker test execution.

Preserves all original Phase 6 artifacts untouched under `model_runs/phase6_*`.
Writes all 30-run outputs strictly under `experiments/research_benchmark/v27/`.
"""

from __future__ import annotations

import csv
import json
import random
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BENCH_DIR = Path("experiments/research_benchmark")
V27_DIR = BENCH_DIR / "v27"
sys.path.insert(0, str(BENCH_DIR / "scripts"))

from ollama_eval_runner import (
    DEFAULT_MODEL,
    run_single_ollama_eval,
    warmup_and_verify_ollama,
)


def randomized_three_way_order(task_id: str, seed: int = 42) -> tuple[str, str, str]:
    rng = random.Random(f"v27_3way:{seed}:{task_id}")
    order = ["A_bm25_baseline", "B_graphlox_v26", "C_graphlox_v27"]
    rng.shuffle(order)
    return (order[0], order[1], order[2])


def _load_retrieval_record(tid: str, cond: str, budget: int) -> dict[str, Any]:
    if cond == "C_graphlox_v27":
        p = V27_DIR / "retrieval/raw" / tid / f"{cond}_b{budget}.json"
    else:
        p = BENCH_DIR / "retrieval/raw" / tid / f"{cond}_b{budget}.json"
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> None:
    budget = 2000
    tasks = json.loads((BENCH_DIR / "tasks/tasks_public.json").read_text(encoding="utf-8"))
    gt_all = json.loads((BENCH_DIR / "datasets/ground_truth_eval_only.json").read_text(encoding="utf-8"))

    runs_dir = V27_DIR / "model_runs/phase9_30runs"
    patches_dir = V27_DIR / "patches/phase9"
    tests_dir = V27_DIR / "test_results/phase9"
    for d in (runs_dir, patches_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Initial verified Ollama warmup
    print(f"Warming up & verifying Ollama {DEFAULT_MODEL} ...", flush=True)
    warmup_log: list[dict[str, Any]] = []
    w0 = warmup_and_verify_ollama(model=DEFAULT_MODEL, keep_alive="25m", timeout_s=240)
    warmup_log.append({"stage": "initial", **w0})
    print(f"Warmup VERIFIED: digest={w0['digest'][:12]} warmup_s={w0['warmup_elapsed_s']}s", flush=True)

    t_all = time.perf_counter()
    rows: list[dict[str, Any]] = []

    for idx, task in enumerate(tasks, start=1):
        tid = task["task_id"]
        gt = gt_all[tid]
        snap = Path(task["snapshot_path"])
        order = randomized_three_way_order(tid, seed=42)

        # Verify model still loaded before every paired triple (recorded separately)
        wt = warmup_and_verify_ollama(model=DEFAULT_MODEL, keep_alive="25m", timeout_s=240)
        warmup_log.append({"stage": f"pre_task_{tid}", **wt})
        print(f"\n[{idx}/10] {tid} | order={order} | verified_warm={wt['warmup_elapsed_s']}s", flush=True)

        for cond in order:
            raw_ret = _load_retrieval_record(tid, cond, budget)
            ret = raw_ret["retrieval"]
            ret_ev = raw_ret["evaluation"]
            run_file = runs_dir / f"{tid}__{cond}.json"

            if run_file.is_file():
                res = json.loads(run_file.read_text(encoding="utf-8"))
                print(f"  [RESUMED] {cond}: class={res['classification']}", flush=True)
            else:
                res = run_single_ollama_eval(
                    task_id=tid,
                    condition=cond,
                    snapshot_path=snap,
                    task_description=task["task_description"],
                    rendered_context=ret["rendered_context"],
                    context_tokens=ret["tokens_used"],
                    docker_image=gt["docker_image"],
                    test_command=gt["test_command"],
                    fail_to_pass_tests=gt["fail_to_pass_tests"],
                    model=DEFAULT_MODEL,
                    keep_alive="25m",
                    timeout_s=300,
                )
                res["retrieval_summary"] = {
                    "token_budget": budget,
                    "tokens_used": ret["tokens_used"],
                    "index_ms": ret["index_ms"],
                    "query_ms": ret["query_ms"],
                    "file_precision": ret_ev["file_precision"],
                    "file_recall": ret_ev["file_recall"],
                    "file_f1": ret_ev["file_f1"],
                    "symbol_recall": ret_ev["symbol_recall"],
                    "selected_files": ret["selected_files"],
                }
                run_file.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")

                if res.get("extracted_patch"):
                    (patches_dir / f"{tid}__{cond}.patch").write_text(res["extracted_patch"], encoding="utf-8")
                if res.get("test_result", {}).get("executed"):
                    (tests_dir / f"{tid}__{cond}.json").write_text(
                        json.dumps(res["test_result"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
                    )

                print(
                    f"  {cond}: class={res['classification']} | "
                    f"ctx_tok={ret['tokens_used']} | prompt_tok={res.get('prompt_eval_count')} | "
                    f"out_tok={res.get('eval_count')} | wall={res.get('wall_elapsed_s')}s",
                    flush=True,
                )

            rs = res["retrieval_summary"]
            rows.append({
                "task_id": tid,
                "condition": cond,
                "execution_order": order.index(cond) + 1,
                "token_budget": budget,
                "context_tokens": rs["tokens_used"],
                "retrieval_query_ms": rs["query_ms"],
                "file_precision": rs["file_precision"],
                "file_recall": rs["file_recall"],
                "file_f1": rs["file_f1"],
                "symbol_recall": rs["symbol_recall"],
                "prompt_eval_count": res.get("prompt_eval_count"),
                "eval_count": res.get("eval_count"),
                "prompt_eval_duration_ms": res.get("prompt_eval_duration_ms"),
                "eval_duration_ms": res.get("eval_duration_ms"),
                "total_duration_ms": res.get("total_duration_ms"),
                "wall_elapsed_s": res.get("wall_elapsed_s"),
                "patch_extracted": res.get("patch_extracted", False),
                "patch_valid": res.get("patch_valid", False),
                "patch_applied": res.get("patch_application", {}).get("applied", False),
                "tests_executed": res.get("test_result", {}).get("executed", False),
                "tests_passed": res.get("test_result", {}).get("passed", False),
                "classification": res["classification"],
            })

    csv_path = V27_DIR / "metrics/phase9_30runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    agg: dict[str, dict[str, Any]] = {}
    for cond in ("A_bm25_baseline", "B_graphlox_v26", "C_graphlox_v27"):
        sub = [r for r in rows if r["condition"] == cond]
        n = len(sub)
        vp = [r["prompt_eval_count"] for r in sub if r["prompt_eval_count"] is not None]
        vo = [r["eval_count"] for r in sub if r["eval_count"] is not None]
        vg = [r["eval_duration_ms"] for r in sub if r["eval_duration_ms"] is not None]
        vt = [r["total_duration_ms"] for r in sub if r["total_duration_ms"] is not None]
        cc: dict[str, int] = {}
        for r in sub:
            cc[r["classification"]] = cc.get(r["classification"], 0) + 1
        agg[cond] = {
            "n_tasks": n,
            "patch_extracted_count": sum(1 for r in sub if r["patch_extracted"]),
            "patch_valid_count": sum(1 for r in sub if r["patch_valid"]),
            "patch_applied_count": sum(1 for r in sub if r["patch_applied"]),
            "existing_tests_passed_count": sum(1 for r in sub if r["tests_passed"]),
            "mean_file_precision": round(sum(r["file_precision"] for r in sub) / n, 4),
            "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
            "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
            "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
            "mean_context_tokens": round(sum(r["context_tokens"] for r in sub) / n, 1),
            "mean_prompt_tokens": round(sum(vp) / len(vp), 1) if vp else None,
            "mean_output_tokens": round(sum(vo) / len(vo), 1) if vo else None,
            "mean_gen_duration_ms": round(sum(vg) / len(vg), 1) if vg else None,
            "mean_total_duration_ms": round(sum(vt) / len(vt), 1) if vt else None,
            "classifications": cc,
        }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "budget": budget,
        "model": DEFAULT_MODEL,
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "warmup_log": warmup_log,
        "by_condition": agg,
    }
    (V27_DIR / "metrics/phase9_30runs_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\nPHASE 9 30-RUN MODEL EVALUATION COMPLETE in {summary['elapsed_s']}s.", flush=True)


if __name__ == "__main__":
    main()
