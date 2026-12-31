"""Phase 6 Model-Assisted Evaluation Runner (Option 1: Unmodified GraphLox v2.6 vs BM25).

Modes:
- `--mode validate1`: Validates the complete pipeline on `django__django-10554` (2 runs).
- `--mode full20`: Executes all 10 frozen Django tasks x 2 conditions = 20 runs,
  saving every raw response, patch, worktree result, test log, CSV, and summary JSON.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
BENCH_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from ollama_eval_runner import (
    DEFAULT_MODEL,
    randomized_condition_order,
    run_single_ollama_eval,
    warmup_and_verify_ollama,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("validate1", "full20"), required=True)
    parser.add_argument("--budget", type=int, default=2000)
    args = parser.parse_args()

    public_tasks = json.loads((BENCH_DIR / "tasks" / "tasks_public.json").read_text(encoding="utf-8"))
    ground_truth = json.loads((BENCH_DIR / "datasets" / "ground_truth_eval_only.json").read_text(encoding="utf-8"))

    if args.mode == "validate1":
        selected_tasks = [t for t in public_tasks if t["task_id"] == "django__django-10554"]
        out_dir = BENCH_DIR / "model_runs" / "phase6_validation_1task"
    else:
        selected_tasks = public_tasks
        out_dir = BENCH_DIR / "model_runs" / "phase6_20runs"

    out_dir.mkdir(parents=True, exist_ok=True)
    patches_dir = BENCH_DIR / "patches" / "phase6"
    tests_dir = BENCH_DIR / "test_results" / "phase6"
    patches_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)

    # 1. Verified Ollama warmup (recorded separately from generation latency)
    print(f"Warming up and verifying Ollama model {DEFAULT_MODEL} ...", flush=True)
    warmup_info = warmup_and_verify_ollama(model=DEFAULT_MODEL, keep_alive="20m", timeout_s=240)
    (out_dir / "warmup_verification.json").write_text(
        json.dumps(warmup_info, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"Warmup VERIFIED: digest={warmup_info['digest'][:12]} "
        f"warmup_s={warmup_info['warmup_elapsed_s']}s load_ms={warmup_info['load_duration_ms']}ms",
        flush=True,
    )

    t_all = time.perf_counter()
    rows: list[dict[str, Any]] = []

    for idx, task in enumerate(selected_tasks, start=1):
        tid = task["task_id"]
        gt = ground_truth[tid]
        snap = Path(task["snapshot_path"])
        order = randomized_condition_order(tid, seed=42)
        print(f"\n[{idx}/{len(selected_tasks)}] Task {tid} | randomized order={order}", flush=True)

        for cond in order:
            raw_ret_path = BENCH_DIR / "retrieval" / "raw" / tid / f"{cond}_b{args.budget}.json"
            raw_ret = json.loads(raw_ret_path.read_text(encoding="utf-8"))
            ret = raw_ret["retrieval"]
            ret_ev = raw_ret["evaluation"]

            run_file = out_dir / f"{tid}__{cond}.json"
            if args.mode == "full20" and run_file.is_file():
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
                    keep_alive="20m",
                    timeout_s=300,
                )
                # Attach retrieval metadata for full auditability
                res["retrieval_summary"] = {
                    "token_budget": args.budget,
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
                    (patches_dir / f"{tid}__{cond}.patch").write_text(
                        res["extracted_patch"], encoding="utf-8"
                    )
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
                "token_budget": args.budget,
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

    if args.mode == "validate1":
        (out_dir / "validation_summary.json").write_text(
            json.dumps({"warmup": warmup_info, "runs": rows, "elapsed_s": round(time.perf_counter() - t_all, 2)}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\n1-TASK VALIDATION COMPLETE in {time.perf_counter() - t_all:.1f}s.", flush=True)
    else:
        csv_path = BENCH_DIR / "metrics" / "phase6_20runs.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

        # Aggregate summary by condition
        agg: dict[str, dict[str, Any]] = {}
        for cond in ("A_bm25_baseline", "B_graphlox_v26"):
            sub = [r for r in rows if r["condition"] == cond]
            n = len(sub)
            valid_prompt = [r["prompt_eval_count"] for r in sub if r["prompt_eval_count"] is not None]
            valid_out = [r["eval_count"] for r in sub if r["eval_count"] is not None]
            valid_eval_ms = [r["eval_duration_ms"] for r in sub if r["eval_duration_ms"] is not None]
            valid_tot_ms = [r["total_duration_ms"] for r in sub if r["total_duration_ms"] is not None]
            class_counts: dict[str, int] = {}
            for r in sub:
                class_counts[r["classification"]] = class_counts.get(r["classification"], 0) + 1
            agg[cond] = {
                "n_tasks": n,
                "resolved_count": sum(1 for r in sub if r["classification"] == "resolved"),
                "resolved_rate": round(sum(1 for r in sub if r["classification"] == "resolved") / n, 4),
                "patch_extracted_count": sum(1 for r in sub if r["patch_extracted"]),
                "patch_valid_count": sum(1 for r in sub if r["patch_valid"]),
                "patch_applied_count": sum(1 for r in sub if r["patch_applied"]),
                "tests_passed_count": sum(1 for r in sub if r["tests_passed"]),
                "mean_file_precision": round(sum(r["file_precision"] for r in sub) / n, 4),
                "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
                "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
                "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
                "mean_context_tokens": round(sum(r["context_tokens"] for r in sub) / n, 1),
                "mean_prompt_tokens": round(sum(valid_prompt) / len(valid_prompt), 1) if valid_prompt else None,
                "mean_output_tokens": round(sum(valid_out) / len(valid_out), 1) if valid_out else None,
                "mean_gen_duration_ms": round(sum(valid_eval_ms) / len(valid_eval_ms), 1) if valid_eval_ms else None,
                "mean_total_duration_ms": round(sum(valid_tot_ms) / len(valid_tot_ms), 1) if valid_tot_ms else None,
                "classifications": class_counts,
            }

        summary = {
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "budget": args.budget,
            "model": DEFAULT_MODEL,
            "warmup": warmup_info,
            "total_runs": len(rows),
            "elapsed_s": round(time.perf_counter() - t_all, 2),
            "by_condition": agg,
        }
        (BENCH_DIR / "metrics" / "phase6_summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"\nPHASE 6 20-RUN EVALUATION COMPLETE in {summary['elapsed_s']}s.", flush=True)


if __name__ == "__main__":
    main()
