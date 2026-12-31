"""Phase 6 & 7 Live Benchmark Runner for `v30-coding-intelligence-candidate-01` vs Frozen `v2.9`.

STRICT RESEARCH INTEGRITY:
- Steps 1-6 run strictly inside `CodingOrchestrator` (existing base-repo tests ONLY; NEVER exposes
  or runs the held-out SWE-bench `test_patch` during validation or revision!).
- Step 7 applies `state.best_patch` + official held-out `test_patch` inside the official SWE-bench
  Docker container to measure authentic `resolved_official_f2p`.
"""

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
CAMP_V30 = Path("experiments/research_benchmark/v30_coding_intelligence_campaign")

sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_OLD / "model_evaluation").resolve()))
sys.path.insert(0, str((CAMP_CR / "forensics").resolve()))

from analyze_30_runs import _extract_delivered_lines_by_file, _extract_symbol_spans
from graphlox.product.v30_coding_intelligence import CodingOrchestrator, OrchestratorConfig, V30_VERSION
from ollama_eval_runner import OLLAMA_GENERATE, warmup_and_verify_ollama
from openrouter_campaign_runner import run_official_swebench_docker_eval

MODEL_NAME = "qwen2.5-coder:7b"


def verify_all_frozen_checksums() -> None:
    checks = [
        ("protected", "experiments/research_benchmark/environment/protected_checksums.json", True),
        ("v2.8", "experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json", False),
        ("v28-CR", "experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json", False),
        ("v2.9", "experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json", False),
    ]
    for label, p, nested in checks:
        d = json.loads(Path(p).read_text())
        for rel, val in sorted(d["files"].items()):
            exp = val["expected"] if nested else val
            act = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
            assert act == exp, f"CHECKSUM MISMATCH ({label}): {rel}"


def make_ollama_caller() -> Any:
    def _call(system_prompt: str, user_prompt: str, max_tokens: int) -> dict[str, Any]:
        payload = {
            "model": MODEL_NAME,
            "system": system_prompt,
            "prompt": user_prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.0,
                "top_p": 1.0,
                "seed": 42,
                "num_ctx": 4096,
                "num_predict": max_tokens,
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
            return {
                "ok": False,
                "error": str(exc),
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "wall_s": round(time.perf_counter() - t0, 2),
            }

    return _call


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation"), required=True)
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--task-ids", default="")
    parser.add_argument("--max-tasks", type=int, default=5)
    parser.add_argument("--max-revisions", type=int, default=2)
    args = parser.parse_args()

    verify_all_frozen_checksums()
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

    out_dir = CAMP_V30 / args.split / args.stage_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    orch = CodingOrchestrator(
        OrchestratorConfig(
            exploration_token_budget=2000,
            plan_expansion_budget=600,
            max_revisions=args.max_revisions,
            implement_max_tokens=1024,
            run_existing_docker_tests=True,
            docker_timeout_s=180,
        )
    )
    llm = make_ollama_caller()
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        snap = Path(task["snapshot_path"])
        gt = gt_all[tid]
        rf = out_dir / f"{tid}__v30.json"

        if rf.is_file():
            rec = json.loads(rf.read_text())
            print(f"  [RESUMED] {tid}: {rec['final_classification']}", flush=True)
        else:
            print(f"\n[{idx}/{len(pool)}] Running v3.0 7-step workflow on {tid} ({rep})...", flush=True)
            state = orch.run(
                task_id=tid,
                repository_id=rep,
                snapshot_path=snap,
                issue_description=task["task_description"],
                llm_call=llm,
                state_dir=CAMP_OLD / "retrieval/indexes" / tid,
                docker_image=gt["docker_image"],
                base_test_command=gt["test_command"],
            )

            # Evaluate exploration & plan grounding against gold (offline eval only!)
            gold_files = set(gt["expected_files_evaluation_only"])
            exp_files = set(state.exploration.get("selected_files") or [])
            plan_files = set(state.plan.get("verified_existing_files") or [])
            frec = round(len(gold_files & exp_files) / max(1, len(gold_files)), 4)
            plan_hit = round(len(gold_files & plan_files) / max(1, len(gold_files)), 4)

            best_att = state.attempts[state.best_attempt_index] if state.best_attempt_index is not None else None
            valid_patch = bool(best_att and best_att.patch_valid)
            applied_patch = bool(best_att and best_att.patch_applied)
            ex_passed = bool(best_att and best_att.existing_tests_passed)

            # STEP 7: Official SWE-bench Docker Verification (with official held-out test_patch!)
            official_res: dict[str, Any] = {"executed": False, "resolved_official_f2p": False}
            if state.best_patch is not None:
                official_res = run_official_swebench_docker_eval(
                    repo_id=rep,
                    docker_image=gt["docker_image"],
                    model_patch=state.best_patch,
                    official_test_patch=tp_all[tid],
                    test_command=gt["test_command"],
                    fail_to_pass_tests=gt["fail_to_pass_tests"],
                )

            if official_res.get("resolved_official_f2p"):
                final_cls = "resolved_official_f2p"
            elif official_res.get("executed"):
                final_cls = "test_failure"
            elif applied_patch:
                final_cls = "environment_failure"
            else:
                final_cls = "no_applicable_patch"

            rec = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "version": V30_VERSION,
                "task_id": tid,
                "repository_id": rep,
                "split": args.split,
                "metrics": {
                    "issue_parse_ok": bool(state.issue_analysis.get("parse_ok")),
                    "file_recall": frec,
                    "plan_parse_ok": bool(state.plan.get("parse_ok")),
                    "plan_gold_file_recall": plan_hit,
                    "plan_expanded_symbols": int(state.plan.get("expanded_symbol_blocks_count", 0)),
                    "attempts_count": len(state.attempts),
                    "valid_patch": valid_patch,
                    "applied_patch": applied_patch,
                    "existing_tests_passed": ex_passed,
                    "official_docker_executed": bool(official_res.get("executed")),
                    "resolved_official_f2p": bool(official_res.get("resolved_official_f2p")),
                    "model_calls": state.model_calls,
                    "retrieval_calls": state.retrieval_calls,
                    "total_prompt_tokens": state.total_prompt_tokens,
                    "total_completion_tokens": state.total_completion_tokens,
                    "workflow_wall_s": state.total_wall_s,
                },
                "official_verification": official_res,
                "final_classification": final_cls,
                "workflow_state": state.to_dict(),
            }
            rf.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            m = rec["metrics"]
            print(
                f"  DONE {tid:32s} | FRec={m['file_recall']:.2f} PlanRec={m['plan_gold_file_recall']:.2f} "
                f"| calls={m['model_calls']} att={m['attempts_count']} app={int(m['applied_patch'])} "
                f"exPass={int(m['existing_tests_passed'])} F2P={int(m['resolved_official_f2p'])} | {final_cls} ({m['workflow_wall_s']:.0f}s)",
                flush=True,
            )

        m = rec["metrics"]
        rows.append({
            "task_id": tid,
            "repository_id": rep,
            "split": args.split,
            "final_classification": rec["final_classification"],
            **m,
        })

    n = len(rows)
    summary = {
        "stage": args.stage_tag,
        "version": V30_VERSION,
        "split": args.split,
        "n_tasks": n,
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "issue_parse_rate": round(sum(1 for r in rows if r["issue_parse_ok"]) / n, 4),
        "mean_file_recall": round(sum(r["file_recall"] for r in rows) / n, 4),
        "plan_parse_rate": round(sum(1 for r in rows if r["plan_parse_ok"]) / n, 4),
        "mean_plan_gold_file_recall": round(sum(r["plan_gold_file_recall"] for r in rows) / n, 4),
        "valid_patches": sum(1 for r in rows if r["valid_patch"]),
        "applied_patches": sum(1 for r in rows if r["applied_patch"]),
        "existing_tests_passed": sum(1 for r in rows if r["existing_tests_passed"]),
        "official_docker_executed": sum(1 for r in rows if r["official_docker_executed"]),
        "resolved_official_f2p": sum(1 for r in rows if r["resolved_official_f2p"]),
        "mean_model_calls": round(sum(r["model_calls"] for r in rows) / n, 2),
        "mean_retrieval_calls": round(sum(r["retrieval_calls"] for r in rows) / n, 2),
        "mean_prompt_tokens": round(sum(r["total_prompt_tokens"] for r in rows) / n, 1),
        "mean_completion_tokens": round(sum(r["total_completion_tokens"] for r in rows) / n, 1),
        "mean_wall_s": round(sum(r["workflow_wall_s"] for r in rows) / n, 1),
    }
    (CAMP_V30 / args.split / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (CAMP_V30 / args.split / f"{args.stage_tag}_results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n=== {args.stage_tag} COMPLETE ===\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
