"""Local Free Model Evaluation (`qwen2.5-coder:7b` via Ollama) WITH Official SWE-bench `test_patch` Docker Verification.

Evaluates 3 conditions (`A_bm25_baseline`, `C_graphlox_v27`, `D_graphlox_v28`) in randomized paired order
using verified Ollama warmup (`/api/ps`) and runs BOTH the model's generated patch AND the official
held-out SWE-bench `test_patch` inside the official SWE-bench Docker container (`resolved_official_f2p`).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_DIR = Path("experiments/research_benchmark/overnight_full_campaign")
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_DIR / "model_evaluation").resolve()))

from ollama_eval_runner import (
    OLLAMA_GENERATE,
    SYSTEM_PROMPT,
    apply_patch_in_isolated_worktree,
    build_user_prompt,
    extract_unified_diff,
    validate_unified_diff,
    warmup_and_verify_ollama,
)
from openrouter_campaign_runner import (
    run_official_swebench_docker_eval,
    verify_protected_checksums,
)

MODEL_NAME = "qwen2.5-coder:7b"
SYSTEMS = ("A_bm25_baseline", "C_graphlox_v27", "D_graphlox_v28")


def generate_patch_with_ollama(
    *,
    model: str,
    task_description: str,
    rendered_context: str,
    num_ctx: int = 4096,
    num_predict: int = 1024,
    seed: int = 42,
    timeout_s: int = 300,
    keep_alive: str = "30m",
) -> dict[str, Any]:
    prompt = build_user_prompt(task_description, rendered_context)
    payload = {
        "model": model,
        "system": SYSTEM_PROMPT,
        "prompt": prompt,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": seed,
            "num_ctx": num_ctx,
            "num_predict": num_predict,
        },
    }
    req = urllib.request.Request(
        OLLAMA_GENERATE,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return {
            "ok": True,
            "raw_response": body.get("response", ""),
            "prompt_eval_count": body.get("prompt_eval_count"),
            "eval_count": body.get("eval_count"),
            "eval_duration_ms": round(body.get("eval_duration", 0) / 1e6, 1),
            "prompt_eval_duration_ms": round(body.get("prompt_eval_duration", 0) / 1e6, 1),
            "wall_s": round(time.perf_counter() - t0, 2),
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "wall_s": round(time.perf_counter() - t0, 2),
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation"), required=True)
    parser.add_argument("--budget", type=int, default=2000)
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--checkpoint-name", required=True)
    parser.add_argument("--max-tasks", type=int, default=10)
    args = parser.parse_args()

    all_tasks = json.loads((CAMP_DIR / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
    gt_all = json.loads((CAMP_DIR / "manifests/ground_truth_80_eval_only.json").read_text(encoding="utf-8"))
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text(encoding="utf-8"))["test_patches"]

    pool = [t for t in all_tasks if t["split"] == args.split and t["in_model_eval"]]
    pool.sort(key=lambda x: x["task_id"])
    pool = pool[: args.max_tasks]

    verify_protected_checksums(f"pre_{args.checkpoint_name}")
    warmup = warmup_and_verify_ollama(model=MODEL_NAME, keep_alive="30m", timeout_s=300)
    print(f"Ollama warmup verified: {warmup}", flush=True)

    out_runs = CAMP_DIR / "model_evaluation" / args.stage_tag
    out_patches = CAMP_DIR / "patches" / args.stage_tag
    out_tests = CAMP_DIR / "tests" / args.stage_tag
    for d in (out_runs, out_patches, out_tests):
        d.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        gt = gt_all[tid]
        snap = Path(task["snapshot_path"])
        off_tp = tp_all[tid]

        order = list(SYSTEMS)
        random.Random(f"ollama:{args.stage_tag}:{tid}:42").shuffle(order)
        print(f"\n[{idx}/{len(pool)}] {tid} ({rep}) | order={order}", flush=True)

        for sys_name in order:
            run_file = out_runs / f"{tid}__{sys_name}__qwen25_7b.json"
            ret_rec = json.loads(
                (CAMP_DIR / "retrieval/raw" / tid / f"{sys_name}_b{args.budget}.json").read_text(encoding="utf-8")
            )
            ret = ret_rec["retrieval"]
            ret_ev = ret_rec["evaluation"]

            if run_file.is_file():
                rec = json.loads(run_file.read_text(encoding="utf-8"))
                print(f"  [RESUMED] {sys_name}: {rec['classification']}", flush=True)
            else:
                gen = generate_patch_with_ollama(
                    model=MODEL_NAME,
                    task_description=task["task_description"],
                    rendered_context=ret["rendered_context"],
                    num_ctx=4096,
                    num_predict=1024,
                    seed=42,
                    timeout_s=300,
                    keep_alive="30m",
                )

                patch_txt = None
                extract_note = ""
                val_ok = False
                val_errs: list[str] = []
                app_res: dict[str, Any] = {"applied": False}
                test_res: dict[str, Any] = {"executed": False, "resolved_official_f2p": False}

                if not gen["ok"]:
                    classification = "generation_failure"
                else:
                    patch_txt, extract_note = extract_unified_diff(gen["raw_response"])
                    if patch_txt is None:
                        classification = "extraction_failure"
                    else:
                        val_ok, val_errs = validate_unified_diff(patch_txt)
                        if not val_ok:
                            classification = "validation_failure"
                        else:
                            app_res = apply_patch_in_isolated_worktree(snap, patch_txt)
                            if not app_res["applied"]:
                                classification = "patch_application_failure"
                            else:
                                test_res = run_official_swebench_docker_eval(
                                    repo_id=rep,
                                    docker_image=gt["docker_image"],
                                    model_patch=patch_txt,
                                    official_test_patch=off_tp,
                                    test_command=gt["test_command"],
                                    fail_to_pass_tests=gt["fail_to_pass_tests"],
                                )
                                if not test_res["executed"]:
                                    classification = "environment_failure"
                                elif test_res["resolved_official_f2p"]:
                                    classification = "resolved_official_f2p"
                                else:
                                    classification = "test_failure"

                rec = {
                    "run_id": f"{args.stage_tag}__{tid}__{sys_name}__qwen25_7b",
                    "timestamp_utc": datetime.now(UTC).isoformat(),
                    "stage": args.stage_tag,
                    "split": args.split,
                    "task_id": tid,
                    "repository_id": rep,
                    "condition": sys_name,
                    "model": MODEL_NAME,
                    "retrieval_summary": {
                        "token_budget": args.budget,
                        "tokens_used": ret["tokens_used"],
                        "query_ms": ret["query_ms"],
                        "file_precision": ret_ev["file_precision"],
                        "file_recall": ret_ev["file_recall"],
                        "file_f1": ret_ev["file_f1"],
                        "symbol_recall": ret_ev["symbol_recall"],
                    },
                    "generation": gen,
                    "extract_note": extract_note,
                    "patch_extracted": patch_txt is not None,
                    "patch_valid": val_ok,
                    "validation_errors": val_errs,
                    "patch_application": app_res,
                    "test_result": test_res,
                    "classification": classification,
                    "extracted_patch": patch_txt,
                }
                run_file.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                if patch_txt:
                    (out_patches / f"{tid}__{sys_name}__qwen25_7b.patch").write_text(patch_txt, encoding="utf-8")
                if test_res.get("executed"):
                    (out_tests / f"{tid}__{sys_name}__qwen25_7b.json").write_text(
                        json.dumps(test_res, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                    )
                print(
                    f"  {sys_name:16s} | {classification:25s} | "
                    f"in={gen.get('prompt_eval_count')} out={gen.get('eval_count')} "
                    f"gen={gen.get('wall_s', 0):.1f}s rec={ret_ev['file_recall']*100:.0f}%",
                    flush=True,
                )

            rs = rec["retrieval_summary"]
            gn = rec["generation"]
            rows.append({
                "stage": args.stage_tag,
                "split": args.split,
                "task_id": tid,
                "repository_id": rep,
                "condition": sys_name,
                "model": MODEL_NAME,
                "context_tokens": rs["tokens_used"],
                "file_recall": rs["file_recall"],
                "file_f1": rs["file_f1"],
                "symbol_recall": rs["symbol_recall"],
                "prompt_tokens": gn.get("prompt_eval_count"),
                "completion_tokens": gn.get("eval_count"),
                "gen_wall_s": gn.get("wall_s"),
                "patch_extracted": rec["patch_extracted"],
                "patch_valid": rec["patch_valid"],
                "patch_applied": rec["patch_application"].get("applied", False),
                "tests_executed": rec["test_result"].get("executed", False),
                "resolved_official_f2p": rec["test_result"].get("resolved_official_f2p", False),
                "classification": rec["classification"],
            })

    verify_protected_checksums(f"post_{args.checkpoint_name}")

    csv_path = CAMP_DIR / "model_evaluation" / f"{args.stage_tag}_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    agg: dict[str, Any] = {}
    for sys_name in SYSTEMS:
        sub = [r for r in rows if r["condition"] == sys_name]
        n = len(sub)
        cc: dict[str, int] = {}
        for r in sub:
            cc[r["classification"]] = cc.get(r["classification"], 0) + 1
        agg[sys_name] = {
            "n_tasks": n,
            "extracted": sum(1 for r in sub if r["patch_extracted"]),
            "valid": sum(1 for r in sub if r["patch_valid"]),
            "applied": sum(1 for r in sub if r["patch_applied"]),
            "tests_executed": sum(1 for r in sub if r["tests_executed"]),
            "resolved_official_f2p": sum(1 for r in sub if r["resolved_official_f2p"]),
            "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
            "mean_file_f1": round(sum(r["file_f1"] for r in sub) / n, 4),
            "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
            "mean_context_tokens": round(sum(r["context_tokens"] for r in sub) / n, 1),
            "mean_gen_wall_s": round(sum(float(r["gen_wall_s"] or 0) for r in sub) / n, 2),
            "classifications": cc,
        }

    summary = {
        "checkpoint": args.checkpoint_name,
        "stage": args.stage_tag,
        "split": args.split,
        "model": MODEL_NAME,
        "budget": args.budget,
        "warmup": warmup,
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "by_condition": agg,
    }
    (CAMP_DIR / "model_evaluation" / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\n=== LOCAL OLLAMA OFFICIAL EVAL {args.stage_tag} COMPLETE ({summary['elapsed_s']}s) ===")
    print(json.dumps(agg, indent=2))


if __name__ == "__main__":
    main()
