"""Live Coding Evaluation Runner for `v29-source-debug-candidate-01` (Official SWE-bench Docker Verification)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_CR = Path("experiments/research_benchmark/coding_reliability_campaign")
CAMP_SD = Path("experiments/research_benchmark/source_debug_campaign")
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_OLD / "model_evaluation").resolve()))

from graphlox.product.v29_debug import (
    V29DebugEngine,
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
    validate_unified_diff_v29,
)
from ollama_eval_runner import (
    OLLAMA_GENERATE,
    apply_patch_in_isolated_worktree,
    warmup_and_verify_ollama,
)
from openrouter_campaign_runner import run_official_swebench_docker_eval

MODEL_NAME = "qwen2.5-coder:7b"

SYSTEM_P3_V29 = (
    "You are a senior Python software engineer fixing a real repository bug. "
    "Use ONLY the provided issue description and retrieved verbatim repository source context. "
    "Preserve existing public APIs and make minimal, targeted changes. "
    "First write a 2-sentence Diagnosis naming the exact file and function to edit. "
    "Then output ONE OR MORE exact SEARCH/REPLACE edit blocks using this EXACT format:\n"
    "FILE: relative/path/to/file.py\n"
    "<<<SEARCH\n"
    "<exact verbatim lines copied from SOURCE without the line number prefix>\n"
    "===\n"
    "<replacement lines with exact indentation>\n"
    ">>>END\n"
    "Every SEARCH block must match the file verbatim and uniquely (include 3-6 surrounding lines). "
    "Do NOT output unified diffs or line-number prefixes (`123 | `)."
)


def verify_protected() -> None:
    ref = json.loads(Path("experiments/research_benchmark/environment/protected_checksums.json").read_text())
    for rel, info in sorted(ref["files"].items()):
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == info["expected"], f"PROTECTED: {rel}"
    f28 = json.loads((CAMP_OLD / "integrity/frozen_candidate_checksums.json").read_text())
    for rel, exp in sorted(f28["files"].items()):
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == exp, f"V28: {rel}"
    fcr = json.loads((CAMP_CR / "integrity/frozen_cr_checksums.json").read_text())
    for rel, exp in sorted(fcr["files"].items()):
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == exp, f"CR: {rel}"


def call_ollama(user_prompt: str) -> dict[str, Any]:
    payload = {
        "model": MODEL_NAME,
        "system": SYSTEM_P3_V29,
        "prompt": user_prompt,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.0, "top_p": 1.0, "seed": 42, "num_ctx": 4096, "num_predict": 1024},
    }
    req = urllib.request.Request(
        OLLAMA_GENERATE, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return {
            "ok": True,
            "raw_response": body.get("response", ""),
            "prompt_tokens": body.get("prompt_eval_count") or 0,
            "completion_tokens": body.get("eval_count") or 0,
            "wall_s": round(time.perf_counter() - t0, 2),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "prompt_tokens": 0, "completion_tokens": 0, "wall_s": round(time.perf_counter() - t0, 2)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation", "final_heldout"), required=True)
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--task-ids", default="")
    parser.add_argument("--max-tasks", type=int, default=5)
    parser.add_argument("--budget", type=int, default=2000)
    args = parser.parse_args()

    verify_protected()
    warmup = warmup_and_verify_ollama(model=MODEL_NAME, keep_alive="30m", timeout_s=300)
    print(f"Ollama warmup verified ({warmup['warmup_elapsed_s']}s)", flush=True)

    all_tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text())["test_patches"]

    if args.task_ids:
        wanted = set(args.task_ids.split(","))
        pool = [t for t in all_tasks if t["task_id"] in wanted]
    else:
        pool = [t for t in all_tasks if t["split"] == args.split and t["in_model_eval"]]
    pool.sort(key=lambda x: x["task_id"])
    pool = pool[: args.max_tasks]

    out_dir = CAMP_SD / args.split / args.stage_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        snap = Path(task["snapshot_path"])
        gt = gt_all[tid]
        rf = out_dir / f"{tid}__v29_debug_P3.json"
        if rf.is_file():
            rec = json.loads(rf.read_text())
            print(f"  [RESUMED] {tid}: {rec['classification']}", flush=True)
        else:
            eng = V29DebugEngine(snap, state_dir=CAMP_OLD / "retrieval/indexes" / tid, reuse_shared_lexical_if_present=True)
            eng._get_file_hashes_cached()
            tq = time.perf_counter()
            ctx = eng.context(task["task_description"], token_budget=args.budget)
            q_ms = round((time.perf_counter() - tq) * 1000.0, 2)

            gold_files = set(gt["expected_files_evaluation_only"])
            frec = round(len(gold_files & set(ctx["selected_files"])) / max(1, len(gold_files)), 4)

            user_prompt = (
                f"## Issue Description\n{task['task_description'].strip()}\n\n"
                f"## Retrieved Repository Context\n{ctx['rendered_context'].strip()}\n\n"
                "## Instructions\n1. Write `Diagnosis:` (2 concise sentences).\n"
                "2. Output one or more `FILE:` / `<<<SEARCH` / `===` / `>>>END` blocks copying exact verbatim code from SOURCE (no `123 | ` prefixes)."
            )
            gen = call_ollama(user_prompt)
            raw = gen.get("raw_response", "")
            rep_flag, rep_reason = detect_repetition_or_truncation(raw) if gen["ok"] else (False, None)
            edits = extract_search_replace_blocks_v29(raw) if gen["ok"] else []
            comp = compile_search_replace_to_diff_v29(snap, edits) if gen["ok"] else None

            val_ok = False
            app_res: dict[str, Any] = {"applied": False}
            test_res: dict[str, Any] = {"executed": False, "resolved_official_f2p": False}
            patch_txt = None

            if comp and comp.ok and comp.unified_diff:
                patch_txt = comp.unified_diff
                val_ok = validate_unified_diff_v29(patch_txt).valid
                if val_ok:
                    app_res = apply_patch_in_isolated_worktree(snap, patch_txt)
                    if app_res.get("applied"):
                        test_res = run_official_swebench_docker_eval(
                            repo_id=rep, docker_image=gt["docker_image"],
                            model_patch=patch_txt, official_test_patch=tp_all[tid],
                            test_command=gt["test_command"], fail_to_pass_tests=gt["fail_to_pass_tests"],
                        )

            if not gen["ok"]:
                cls = "generation_failure"
            elif not val_ok:
                cls = "repetition_or_truncation" if rep_flag else "compile_or_validation_failure"
            elif not app_res.get("applied"):
                cls = "patch_application_failure"
            elif not test_res.get("executed"):
                cls = "environment_failure"
            elif test_res.get("resolved_official_f2p"):
                cls = "resolved_official_f2p"
            else:
                cls = "test_failure"

            rec = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "task_id": tid, "repository_id": rep, "split": args.split,
                "version": ctx["version"], "budget": args.budget,
                "tokens_used": ctx["tokens_used"], "query_ms": q_ms,
                "file_recall": frec, "selected_files": ctx["selected_files"],
                "generation": gen,
                "repetition_or_truncation": rep_reason,
                "compile_result": comp.to_dict() if comp else None,
                "patch_valid": val_ok, "patch_applied": bool(app_res.get("applied")),
                "patch": patch_txt, "test_result": test_res,
                "resolved_official_f2p": bool(test_res.get("resolved_official_f2p")),
                "classification": cls,
            }
            rf.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(
                f"  [{idx}/{len(pool)}] {tid:32s} | FRec={frec:.2f} Q={q_ms:5.0f}ms | "
                f"valid={int(val_ok)} app={int(rec['patch_applied'])} f2p={int(rec['resolved_official_f2p'])} | {cls} ({gen['wall_s']:.1f}s)",
                flush=True,
            )

        rows.append({
            "task_id": tid, "repository_id": rep, "split": args.split,
            "file_recall": rec["file_recall"], "query_ms": rec["query_ms"],
            "patch_valid": rec["patch_valid"], "patch_applied": rec["patch_applied"],
            "tests_executed": rec["test_result"].get("executed", False),
            "resolved_official_f2p": rec["resolved_official_f2p"],
            "classification": rec["classification"],
            "prompt_tokens": rec["generation"].get("prompt_tokens", 0),
            "completion_tokens": rec["generation"].get("completion_tokens", 0),
            "wall_s": rec["generation"].get("wall_s", 0),
        })

    n = len(rows)
    summary = {
        "stage": args.stage_tag, "split": args.split, "n_tasks": n,
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "mean_file_recall": round(sum(r["file_recall"] for r in rows) / n, 4),
        "mean_query_ms": round(sum(r["query_ms"] for r in rows) / n, 1),
        "valid_patches": sum(1 for r in rows if r["patch_valid"]),
        "applied_patches": sum(1 for r in rows if r["patch_applied"]),
        "tests_executed": sum(1 for r in rows if r["tests_executed"]),
        "resolved_official_f2p": sum(1 for r in rows if r["resolved_official_f2p"]),
        "mean_prompt_tokens": round(sum(r["prompt_tokens"] for r in rows) / n, 1),
        "mean_completion_tokens": round(sum(r["completion_tokens"] for r in rows) / n, 1),
        "mean_wall_s": round(sum(r["wall_s"] for r in rows) / n, 1),
    }
    (CAMP_SD / args.split / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (CAMP_SD / args.split / f"{args.stage_tag}_results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n=== {args.stage_tag} COMPLETE ===\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
