"""Controlled Coding-Reliability Evaluation Runner (P1 Raw Diff vs P2 Diagnosis+Repair vs P3 Search/Replace).

Preserves EVERY artifact honestly:
- Exact system + user prompts, raw model response, original extracted/compiled patch,
  original strict validation, original `git apply` result.
- If repair runs (P2/P3): exact repair prompt, repair response, extra prompt/completion tokens,
  repaired validation, repaired `git apply` result — ALWAYS reported SEPARATELY from original!
- Official SWE-bench Docker container execution with official held-out `test_patch` (`resolved_official_f2p`).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_NEW = Path("experiments/research_benchmark/coding_reliability_campaign")
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_OLD / "model_evaluation").resolve()))

from graphlox.product.v28_candidate import CandidateV28Engine
from graphlox.product.v28_coding_reliability import (
    CodingReliabilityEngine,
    compile_search_replace_to_diff,
    extract_search_replace_blocks,
    validate_unified_diff_strict,
)
from ollama_eval_runner import (
    OLLAMA_GENERATE,
    apply_patch_in_isolated_worktree,
    extract_unified_diff,
    warmup_and_verify_ollama,
)
from openrouter_campaign_runner import run_official_swebench_docker_eval

MODEL_NAME = "qwen2.5-coder:7b"

PROMPT_SPECS: dict[str, dict[str, str]] = {
    "P1_baseline_raw_diff": {
        "system": (
            "You are a senior software engineer fixing a real bug in a Python repository. "
            "Use ONLY the provided issue description and retrieved source context. "
            "Output a valid unified diff (`diff --git a/... b/...`) enclosed in a ```diff code block "
            "that fixes the issue with minimal, targeted changes."
        ),
        "instructions": "Provide a minimal unified diff patch inside a ```diff ... ``` block that resolves the issue.",
    },
    "P2_diagnosis_diff_repair": {
        "system": (
            "You are a senior Python software engineer fixing a real repository bug. "
            "Use ONLY the provided issue description and retrieved verbatim repository source context. "
            "Preserve existing public APIs and make the smallest surgical fix needed. "
            "First write a 2-sentence Diagnosis naming the exact file and function to change. "
            "Then output ONE strictly valid unified diff inside ```diff ... ``` with exact `--- a/...`, `+++ b/...`, "
            "exact verbatim context lines copied from SOURCE (without line numbers), and exact `@@ -old_start,old_count +new_start,new_count @@` line counts "
            "(old_count = unchanged + '-' lines; new_count = unchanged + '+' lines)."
        ),
        "instructions": (
            "1. Write `Diagnosis:` (2 concise sentences naming target file and symbol).\n"
            "2. Output ONE minimal, valid unified diff in a ```diff ... ``` block. Do NOT include line-number prefixes (`123 | `)."
        ),
    },
    "P3_verbatim_search_replace": {
        "system": (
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
        ),
        "instructions": (
            "1. Write `Diagnosis:` (2 concise sentences).\n"
            "2. Output one or more `FILE:` / `<<<SEARCH` / `===` / `>>>END` blocks copying exact verbatim code from SOURCE (no `123 | ` prefixes)."
        ),
    },
}


def verify_all_checksums(label: str) -> None:
    ref = json.loads(Path("experiments/research_benchmark/environment/protected_checksums.json").read_text())
    for rel, info in sorted(ref["files"].items()):
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == info["expected"], f"PROTECTED MISMATCH: {rel}"
    fref = json.loads((CAMP_OLD / "integrity/frozen_candidate_checksums.json").read_text())
    for rel, exp in sorted(fref["files"].items()):
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == exp, f"FROZEN V28 MISMATCH: {rel}"
    with (CAMP_NEW / "integrity/checksums_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"checkpoint": label, "timestamp_utc": datetime.now(UTC).isoformat(), "all_match": True}) + "\n")


def _call_ollama(system_prompt: str, user_prompt: str, *, num_ctx: int = 4096, num_predict: int = 1024) -> dict[str, Any]:
    payload = {
        "model": MODEL_NAME,
        "system": system_prompt,
        "prompt": user_prompt,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.0, "top_p": 1.0, "seed": 42, "num_ctx": num_ctx, "num_predict": num_predict},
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


def _get_context(engine_name: str, task: dict[str, Any], budget: int) -> dict[str, Any]:
    tid = task["task_id"]
    snap = Path(task["snapshot_path"])
    if engine_name == "A_bm25_baseline":
        rec = json.loads((CAMP_OLD / "retrieval/raw" / tid / f"A_bm25_baseline_b{budget}.json").read_text())
        return rec["retrieval"]
    if engine_name == "D_graphlox_v28":
        rec = json.loads((CAMP_OLD / "retrieval/raw" / tid / f"D_graphlox_v28_b{budget}.json").read_text())
        return rec["retrieval"]
    if engine_name == "E_coding_reliability":
        eng = CodingReliabilityEngine(
            snap, state_dir=CAMP_OLD / "retrieval/indexes" / tid, reuse_shared_lexical_if_present=True
        )
        t0 = time.perf_counter()
        ctx = eng.context(task["task_description"], token_budget=budget)
        return {
            "version": ctx["version"],
            "token_budget": budget,
            "tokens_used": ctx["tokens_used"],
            "query_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "selected_files": ctx["selected_files"],
            "selected_snippets": ctx["selected_snippets"],
            "rendered_context": ctx["rendered_context"],
        }
    raise ValueError(engine_name)


def run_one(
    *,
    task: dict[str, Any],
    gt: dict[str, Any],
    off_tp: str,
    engine_name: str,
    protocol: str,
    budget: int,
    allow_repair: bool,
) -> dict[str, Any]:
    tid = task["task_id"]
    rep = task["repository_id"]
    snap = Path(task["snapshot_path"])
    ret = _get_context(engine_name, task, budget)
    gold_files = set(gt["expected_files_evaluation_only"])
    sel_files = set(ret["selected_files"])
    file_rec = round(len(gold_files & sel_files) / max(1, len(gold_files)), 4)

    pspec = PROMPT_SPECS[protocol]
    user_prompt = (
        f"## Issue Description\n{task['task_description'].strip()}\n\n"
        f"## Retrieved Repository Context\n{ret['rendered_context'].strip()}\n\n"
        f"## Instructions\n{pspec['instructions']}"
    )

    gen1 = _call_ollama(pspec["system"], user_prompt)
    orig_patch: str | None = None
    orig_valid = False
    orig_errors: list[str] = []
    orig_app: dict[str, Any] = {"applied": False}

    if gen1["ok"]:
        if protocol == "P3_verbatim_search_replace":
            edits = extract_search_replace_blocks(gen1["raw_response"])
            comp = compile_search_replace_to_diff(snap, edits)
            if comp.ok and comp.unified_diff:
                orig_patch = comp.unified_diff
                vres = validate_unified_diff_strict(orig_patch)
                orig_valid = vres.valid
                orig_errors = list(vres.errors)
                if orig_valid:
                    orig_app = apply_patch_in_isolated_worktree(snap, orig_patch)
            else:
                orig_errors = list(comp.errors)
        else:
            p_txt, ext_note = extract_unified_diff(gen1["raw_response"])
            if p_txt is None:
                orig_errors = [ext_note]
            else:
                orig_patch = p_txt
                vres = validate_unified_diff_strict(orig_patch)
                orig_valid = vres.valid
                orig_errors = list(vres.errors)
                if orig_valid:
                    orig_app = apply_patch_in_isolated_worktree(snap, orig_patch)
    else:
        orig_errors = [gen1.get("error", "generation_error")]

    # Optional 1-shot auditable repair (ONLY when allow_repair=True and original did not apply)
    repair_attempted = False
    repair_prompt = ""
    gen2: dict[str, Any] = {}
    repaired_patch: str | None = None
    repaired_valid = False
    repaired_errors: list[str] = []
    repaired_app: dict[str, Any] = {"applied": False}

    if allow_repair and gen1["ok"] and not orig_app.get("applied", False):
        repair_attempted = True
        fail_reason = "; ".join(orig_errors) if orig_errors else (orig_app.get("check_stderr") or "git apply failed")
        if protocol == "P3_verbatim_search_replace":
            repair_prompt = (
                f"Your previous SEARCH/REPLACE edit failed with:\n{fail_reason}\n\n"
                f"## Retrieved Repository Context (copy SEARCH lines 100% verbatim, NO line-number prefixes)\n"
                f"{ret['rendered_context'].strip()}\n\n"
                f"## Your Previous Attempt\n{gen1['raw_response'][:1500]}\n\n"
                "Fix the SEARCH block so every line matches SOURCE verbatim and output the corrected "
                "`FILE:` / `<<<SEARCH` / `===` / `>>>END` block(s)."
            )
            gen2 = _call_ollama(pspec["system"], repair_prompt)
            if gen2["ok"]:
                edits2 = extract_search_replace_blocks(gen2["raw_response"])
                comp2 = compile_search_replace_to_diff(snap, edits2)
                if comp2.ok and comp2.unified_diff:
                    repaired_patch = comp2.unified_diff
                    v2 = validate_unified_diff_strict(repaired_patch)
                    repaired_valid = v2.valid
                    repaired_errors = list(v2.errors)
                    if repaired_valid:
                        repaired_app = apply_patch_in_isolated_worktree(snap, repaired_patch)
                else:
                    repaired_errors = list(comp2.errors)
        else:
            repair_prompt = (
                f"Your previous unified diff failed validation/application with:\n{fail_reason}\n\n"
                f"## Retrieved Repository Context\n{ret['rendered_context'].strip()}\n\n"
                f"## Your Previous Patch\n{(orig_patch or gen1['raw_response'])[:1500]}\n\n"
                "Output ONLY the corrected, strictly valid unified diff inside ```diff ... ``` with exact hunk counts and exact verbatim context lines."
            )
            gen2 = _call_ollama(pspec["system"], repair_prompt)
            if gen2["ok"]:
                p2, note2 = extract_unified_diff(gen2["raw_response"])
                if p2 is None:
                    repaired_errors = [note2]
                else:
                    repaired_patch = p2
                    v2 = validate_unified_diff_strict(repaired_patch)
                    repaired_valid = v2.valid
                    repaired_errors = list(v2.errors)
                    if repaired_valid:
                        repaired_app = apply_patch_in_isolated_worktree(snap, repaired_patch)

    final_patch = orig_patch if orig_app.get("applied") else (repaired_patch if repaired_app.get("applied") else None)
    used_repair_for_apply = (not orig_app.get("applied", False)) and bool(repaired_app.get("applied", False))

    test_res: dict[str, Any] = {"executed": False, "resolved_official_f2p": False}
    if final_patch is not None:
        test_res = run_official_swebench_docker_eval(
            repo_id=rep,
            docker_image=gt["docker_image"],
            model_patch=final_patch,
            official_test_patch=off_tp,
            test_command=gt["test_command"],
            fail_to_pass_tests=gt["fail_to_pass_tests"],
        )

    if not gen1["ok"]:
        classification = "generation_failure"
    elif final_patch is None:
        if (orig_valid or repaired_valid):
            classification = "patch_application_failure"
        else:
            classification = "validation_or_compile_failure"
    elif not test_res.get("executed"):
        classification = "environment_failure"
    elif test_res.get("resolved_official_f2p"):
        classification = "resolved_official_f2p"
    else:
        classification = "test_failure"

    return {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "task_id": tid,
        "repository_id": rep,
        "engine": engine_name,
        "protocol": protocol,
        "budget": budget,
        "allow_repair": allow_repair,
        "retrieval": {
            "tokens_used": ret["tokens_used"],
            "query_ms": ret["query_ms"],
            "selected_files": ret["selected_files"],
            "file_recall": file_rec,
        },
        "prompts": {"system": pspec["system"], "user": user_prompt, "repair": repair_prompt},
        "generation_orig": gen1,
        "original": {
            "patch": orig_patch,
            "valid": orig_valid,
            "errors": orig_errors,
            "applied": bool(orig_app.get("applied", False)),
            "apply_detail": orig_app,
        },
        "repair": {
            "attempted": repair_attempted,
            "generation": gen2,
            "patch": repaired_patch,
            "valid": repaired_valid,
            "errors": repaired_errors,
            "applied": bool(repaired_app.get("applied", False)),
            "apply_detail": repaired_app,
        },
        "final": {
            "applied": final_patch is not None,
            "used_repair": used_repair_for_apply,
            "test_result": test_res,
            "resolved_official_f2p": bool(test_res.get("resolved_official_f2p", False)),
            "classification": classification,
            "total_prompt_tokens": (gen1.get("prompt_tokens", 0) + gen2.get("prompt_tokens", 0)),
            "total_completion_tokens": (gen1.get("completion_tokens", 0) + gen2.get("completion_tokens", 0)),
            "total_wall_s": round(gen1.get("wall_s", 0) + gen2.get("wall_s", 0), 2),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--split", choices=("development", "validation", "final_heldout"), required=True)
    parser.add_argument("--task-ids", default="", help="Optional comma-separated explicit task IDs")
    parser.add_argument("--max-tasks", type=int, default=10)
    parser.add_argument("--arms", required=True, help="Comma-separated engine:protocol:repair tuples, e.g. E_coding_reliability:P3_verbatim_search_replace:1")
    parser.add_argument("--budget", type=int, default=2000)
    args = parser.parse_args()

    verify_all_checksums(f"pre_{args.stage_tag}")
    warmup = warmup_and_verify_ollama(model=MODEL_NAME, keep_alive="30m", timeout_s=300)
    print(f"Ollama warmup verified: {warmup['warmup_elapsed_s']}s", flush=True)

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

    arms = []
    for spec in args.arms.split(","):
        eng, prot, rep_flag = spec.split(":")
        arms.append((eng, prot, rep_flag == "1"))

    out_dir = CAMP_NEW / args.split / args.stage_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        order = list(arms)
        random.Random(f"cr:{args.stage_tag}:{tid}:42").shuffle(order)
        print(f"\n[{idx}/{len(pool)}] {tid} ({task['repository_id']})", flush=True)
        for eng, prot, allow_rep in order:
            arm_key = f"{eng}__{prot}__rep{int(allow_rep)}"
            rf = out_dir / f"{tid}__{arm_key}.json"
            if rf.is_file():
                rec = json.loads(rf.read_text(encoding="utf-8"))
                print(f"  [RESUMED] {arm_key}: {rec['final']['classification']}", flush=True)
            else:
                rec = run_one(
                    task=task, gt=gt_all[tid], off_tp=tp_all[tid],
                    engine_name=eng, protocol=prot, budget=args.budget, allow_repair=allow_rep,
                )
                rf.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                if rec["original"]["patch"]:
                    pdir = CAMP_NEW / "patches" / args.stage_tag
                    pdir.mkdir(parents=True, exist_ok=True)
                    (pdir / f"{tid}__{arm_key}__orig.patch").write_text(rec["original"]["patch"], encoding="utf-8")
                if rec["repair"]["patch"]:
                    pdir = CAMP_NEW / "patches" / args.stage_tag
                    pdir.mkdir(parents=True, exist_ok=True)
                    (pdir / f"{tid}__{arm_key}__repaired.patch").write_text(rec["repair"]["patch"], encoding="utf-8")
                print(
                    f"  {arm_key:46s} | orig_v={int(rec['original']['valid'])} orig_a={int(rec['original']['applied'])} "
                    f"rep_a={int(rec['repair']['applied'])} f2p={int(rec['final']['resolved_official_f2p'])} "
                    f"| {rec['final']['classification']:28s} | {rec['final']['total_wall_s']:.1f}s",
                    flush=True,
                )
            rows.append({
                "stage": args.stage_tag,
                "split": args.split,
                "task_id": tid,
                "repository_id": task["repository_id"],
                "arm": arm_key,
                "engine": eng,
                "protocol": prot,
                "allow_repair": allow_rep,
                "file_recall": rec["retrieval"]["file_recall"],
                "orig_valid": rec["original"]["valid"],
                "orig_applied": rec["original"]["applied"],
                "repair_attempted": rec["repair"]["attempted"],
                "repaired_valid": rec["repair"]["valid"],
                "repaired_applied": rec["repair"]["applied"],
                "final_applied": rec["final"]["applied"],
                "tests_executed": rec["final"]["test_result"].get("executed", False),
                "resolved_official_f2p": rec["final"]["resolved_official_f2p"],
                "classification": rec["final"]["classification"],
                "total_prompt_tokens": rec["final"]["total_prompt_tokens"],
                "total_completion_tokens": rec["final"]["total_completion_tokens"],
                "total_wall_s": rec["final"]["total_wall_s"],
            })

    verify_all_checksums(f"post_{args.stage_tag}")
    csv_path = CAMP_NEW / args.split / f"{args.stage_tag}_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    agg: dict[str, Any] = {}
    for eng, prot, allow_rep in arms:
        ak = f"{eng}__{prot}__rep{int(allow_rep)}"
        sub = [r for r in rows if r["arm"] == ak]
        n = len(sub)
        agg[ak] = {
            "n_tasks": n,
            "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
            "orig_valid": sum(1 for r in sub if r["orig_valid"]),
            "orig_applied": sum(1 for r in sub if r["orig_applied"]),
            "repair_attempted": sum(1 for r in sub if r["repair_attempted"]),
            "repaired_applied": sum(1 for r in sub if r["repaired_applied"]),
            "final_applied": sum(1 for r in sub if r["final_applied"]),
            "tests_executed": sum(1 for r in sub if r["tests_executed"]),
            "resolved_official_f2p": sum(1 for r in sub if r["resolved_official_f2p"]),
            "mean_prompt_tokens": round(sum(r["total_prompt_tokens"] for r in sub) / n, 1),
            "mean_completion_tokens": round(sum(r["total_completion_tokens"] for r in sub) / n, 1),
            "mean_wall_s": round(sum(r["total_wall_s"] for r in sub) / n, 1),
        }

    summary = {
        "stage": args.stage_tag,
        "split": args.split,
        "budget": args.budget,
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "by_arm": agg,
    }
    (CAMP_NEW / args.split / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\n=== {args.stage_tag} COMPLETE ({summary['elapsed_s']}s) ===")
    print(json.dumps(agg, indent=2))


if __name__ == "__main__":
    main()
