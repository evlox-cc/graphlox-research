"""Controlled Hosted Evaluation Runner — Frozen GraphLox v3.1 Combined + Anthropic Claude Sonnet 5.6.

STRICT RESEARCH INTEGRITY:
- Verifies all 41 protected & frozen checksums before executing any task.
- Instantiates the EXACT frozen `V31CodingOrchestrator` (`v31_combined` configuration:
  exploration_token_budget=2600, plan_expansion_budget=1100, max_revisions=2,
  implement_max_tokens=1280, enable_5tier_ordering=True, enable_multifile_reasoning=True,
  preserve_primary_budget=True) — ZERO modifications to v3.1 prompts, retrieval, or validation.
- Uses ONLY `BudgetGuardedAnthropicCaller` locked to `claude-sonnet-5-6` with a hard $4.50 safe
  stop threshold ($0.50 reserve below the $5.00 credit ceiling).
- Step 7 applies `state.best_patch` + official held-out `test_patch` inside Docker ONCE after
  the workflow exits. Never touches the 40-task Held-Out dataset.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_CLAUDE = Path("experiments/research_benchmark/claude_sonnet_56_evaluation")

sys.path.insert(0, str(Path("src").resolve()))
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_OLD / "model_evaluation").resolve()))
sys.path.insert(0, str(CAMP_CLAUDE.resolve()))

from anthropic_budget_adapter import BudgetGuardedAnthropicCaller, LOCKED_MODEL_ID, SONNET_56_PRICING
from graphlox.live_eval.spending import SpendingLimitExceededError
from graphlox.product.v31_context_investigation import (
    V31_VERSION,
    V31CodingOrchestrator,
    V31OrchestratorConfig,
)
from openrouter_campaign_runner import run_official_swebench_docker_eval

FROZEN_DEV5_TASKS = (
    "django__django-16256",
    "matplotlib__matplotlib-24870",
    "pydata__xarray-3993",
    "pytest-dev__pytest-8399",
    "scikit-learn__scikit-learn-10297",
)
FROZEN_VAL5_TASKS = (
    "astropy__astropy-8707",
    "django__django-13512",
    "matplotlib__matplotlib-25479",
    "psf__requests-1766",
    "pydata__xarray-3095",
)


def verify_all_41_checksums() -> None:
    checks = [
        ("protected", "experiments/research_benchmark/environment/protected_checksums.json", True),
        ("v2.8", "experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json", False),
        ("v28-CR", "experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json", False),
        ("v2.9", "experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json", False),
        ("v3.0", "experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json", False),
        ("v3.1", "experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json", False),
    ]
    for label, p, nested in checks:
        d = json.loads(Path(p).read_text())
        for rel, val in sorted(d["files"].items()):
            exp = val["expected"] if nested else val
            act = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
            assert act == exp, f"CHECKSUM MISMATCH ({label}): {rel}"


def _patched_files_from_diff(patch_text: str | None) -> list[str]:
    if not patch_text:
        return []
    files: list[str] = []
    for ln in patch_text.splitlines():
        if ln.startswith("+++ b/"):
            fp = ln[6:].strip()
            if fp and fp not in files:
                files.append(fp)
    return files


def _read_task_ledger_entries(ledger_path: Path, task_id: str, split: str) -> list[dict[str, Any]]:
    if not ledger_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for ln in ledger_path.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s:
            continue
        o = json.loads(s)
        if o.get("task_id") == task_id and o.get("split") == split:
            out.append(o)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation"), required=True)
    parser.add_argument("--task-ids", default="")
    parser.add_argument("--max-tasks", type=int, default=5)
    args = parser.parse_args()

    verify_all_41_checksums()

    ledger_path = CAMP_CLAUDE / "api_usage_ledger.jsonl"
    llm = BudgetGuardedAnthropicCaller(
        ledger_path=ledger_path,
        model_id=LOCKED_MODEL_ID,
        pricing=SONNET_56_PRICING,
        hard_credit_usd=5.00,
        timeout_seconds=180.0,
    )
    s0 = llm.summary()
    print(
        f"41/41 checksums OK | Model={LOCKED_MODEL_ID} | Prior spend=${s0.total_cost_usd:.5f} "
        f"| Safe remaining=${s0.remaining_safe_budget_usd:.4f} (hard cap $5.00)",
        flush=True,
    )

    # EXACT frozen v31_combined orchestrator configuration (ZERO modifications!)
    orch = V31CodingOrchestrator(
        V31OrchestratorConfig(
            exploration_token_budget=2600,
            plan_expansion_budget=1100,
            max_revisions=2,
            implement_max_tokens=1280,
            run_existing_docker_tests=True,
            docker_timeout_s=180,
            enable_5tier_ordering=True,
            enable_multifile_reasoning=True,
            preserve_primary_budget=True,
        )
    )

    all_tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text())["test_patches"]

    if args.task_ids:
        wanted = set(args.task_ids.split(","))
    else:
        wanted = set(FROZEN_DEV5_TASKS if args.split == "development" else FROZEN_VAL5_TASKS)
    # Never allow Held-Out tasks!
    pool = [t for t in all_tasks if t["task_id"] in wanted and t["split"] == args.split]
    pool.sort(key=lambda x: x["task_id"])
    pool = pool[: args.max_tasks]

    out_dir = CAMP_CLAUDE / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        snap = Path(task["snapshot_path"])
        gt = gt_all[tid]
        rf = out_dir / f"{tid}__claude_sonnet_56.json"

        if rf.is_file():
            rec = json.loads(rf.read_text())
            print(f"  [RESUMED] {tid}: {rec['final_classification']} (${rec['metrics']['task_cost_usd']:.4f})", flush=True)
        else:
            if not llm.can_afford_task(0.25):
                s_now = llm.summary()
                print(
                    f"  [BUDGET STOP] Remaining safe budget ${s_now.remaining_safe_budget_usd:.4f} < $0.25 buffer. Stopping cleanly.",
                    flush=True,
                )
                break

            print(f"\n[{idx}/{len(pool)}] Running frozen v3.1 Combined + {LOCKED_MODEL_ID} on {tid} ({rep})...", flush=True)
            llm.set_context(task_id=tid, split=args.split)
            try:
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
            except SpendingLimitExceededError as exc:
                print(f"  [SPENDING GUARD TRIGGERED] {exc}", flush=True)
                break

            task_ledger = _read_task_ledger_entries(ledger_path, tid, args.split)
            task_cost = round(sum(float(e.get("actual_cost_usd") or 0.0) for e in task_ledger), 6)
            returned_models = sorted({str(e.get("returned_model")) for e in task_ledger if e.get("returned_model")})

            gold_files = set(gt["expected_files_evaluation_only"])
            gold_syms = set(gt.get("expected_symbols_evaluation_only") or [])
            exp_files = set(state.exploration.get("selected_files") or [])
            plan_files = set(state.plan.get("verified_existing_files") or [])
            patched_files = set(_patched_files_from_diff(state.best_patch))
            irrelevant_files = sorted(exp_files - gold_files)

            # Gold symbol recall in delivered context / planned symbols
            plan_syms = {s.split(".")[-1] for s in (state.plan.get("symbols_to_modify") or [])}
            sym_rec_plan = round(len(gold_syms & plan_syms) / max(1, len(gold_syms)), 4) if gold_syms else 0.0

            frec = round(len(gold_files & exp_files) / max(1, len(gold_files)), 4)
            plan_hit = round(len(gold_files & plan_files) / max(1, len(gold_files)), 4)
            patch_gold_cov = round(len(gold_files & patched_files) / max(1, len(gold_files)), 4)
            is_multifile_task = len(gold_files) > 1
            multifile_plan_complete = bool(gold_files.issubset(plan_files))
            multifile_patch_complete = bool(patched_files and gold_files.issubset(patched_files))

            best_att = state.attempts[state.best_attempt_index] if state.best_attempt_index is not None else None
            valid_patch = bool(best_att and best_att.patch_valid)
            applied_patch = bool(best_att and best_att.patch_applied)
            ex_passed = bool(best_att and best_att.existing_tests_passed)

            # Save generated patch separately for clean inspection
            if state.best_patch:
                (out_dir / f"{tid}__best.patch").write_text(state.best_patch, encoding="utf-8")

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

            s_after = llm.summary()
            rec = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "workflow_version": f"{V31_VERSION}-combined",
                "provider": "anthropic",
                "requested_model": LOCKED_MODEL_ID,
                "returned_models": returned_models,
                "task_id": tid,
                "repository_id": rep,
                "split": args.split,
                "irrelevant_retrieved_files": irrelevant_files,
                "api_requests": task_ledger,
                "metrics": {
                    "issue_parse_ok": bool(state.issue_analysis.get("parse_ok")),
                    "file_recall": frec,
                    "gold_symbol_recall_plan": sym_rec_plan,
                    "context_tokens": int(state.exploration.get("tokens_used") or 0),
                    "irrelevant_files_count": len(irrelevant_files),
                    "plan_parse_ok": bool(state.plan.get("parse_ok")),
                    "plan_gold_file_recall": plan_hit,
                    "plan_verified_files_count": len(plan_files),
                    "multifile_plan_complete": multifile_plan_complete,
                    "attempts_count": len(state.attempts),
                    "valid_patch": valid_patch,
                    "applied_patch": applied_patch,
                    "patched_files_count": len(patched_files),
                    "patch_gold_file_coverage": patch_gold_cov,
                    "multifile_patch_complete": multifile_patch_complete,
                    "is_multifile_task": is_multifile_task,
                    "existing_tests_passed": ex_passed,
                    "official_docker_executed": bool(official_res.get("executed")),
                    "resolved_official_f2p": bool(official_res.get("resolved_official_f2p")),
                    "model_calls": state.model_calls,
                    "retrieval_calls": state.retrieval_calls,
                    "total_prompt_tokens": state.total_prompt_tokens,
                    "total_completion_tokens": state.total_completion_tokens,
                    "task_cost_usd": task_cost,
                    "cumulative_campaign_cost_usd": s_after.total_cost_usd,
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
                f"PatchCov={m['patch_gold_file_coverage']:.2f} | calls={m['model_calls']} app={int(m['applied_patch'])} "
                f"exPass={int(m['existing_tests_passed'])} F2P={int(m['resolved_official_f2p'])} | "
                f"{final_cls} ({m['workflow_wall_s']:.1f}s, cost=${m['task_cost_usd']:.4f}, cum=${m['cumulative_campaign_cost_usd']:.4f})",
                flush=True,
            )

        m = rec["metrics"]
        rows.append({
            "task_id": tid,
            "repository_id": rep,
            "split": args.split,
            "requested_model": LOCKED_MODEL_ID,
            "final_classification": rec["final_classification"],
            **m,
        })

    if not rows:
        print("No tasks completed.")
        return

    # Aggregate ALL completed task files in this split directory (so pilot + remaining merge cleanly!)
    all_rows: list[dict[str, Any]] = []
    for rf in sorted(out_dir.glob("*__claude_sonnet_56.json")):
        r = json.loads(rf.read_text())
        all_rows.append({
            "task_id": r["task_id"],
            "repository_id": r["repository_id"],
            "split": r["split"],
            "requested_model": r["requested_model"],
            "final_classification": r["final_classification"],
            **r["metrics"],
        })

    n = len(all_rows)
    mf_rows = [r for r in all_rows if r["is_multifile_task"]]
    s_end = llm.summary()
    summary = {
        "split": args.split,
        "workflow_version": f"{V31_VERSION}-combined",
        "provider": "anthropic",
        "model": LOCKED_MODEL_ID,
        "n_tasks_completed": n,
        "n_multifile_tasks": len(mf_rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "issue_parse_rate": round(sum(1 for r in all_rows if r["issue_parse_ok"]) / n, 4),
        "mean_file_recall": round(sum(r["file_recall"] for r in all_rows) / n, 4),
        "plan_parse_rate": round(sum(1 for r in all_rows if r["plan_parse_ok"]) / n, 4),
        "mean_plan_gold_file_recall": round(sum(r["plan_gold_file_recall"] for r in all_rows) / n, 4),
        "mean_plan_verified_files": round(sum(r["plan_verified_files_count"] for r in all_rows) / n, 2),
        "multifile_plan_complete_count": sum(1 for r in mf_rows if r["multifile_plan_complete"]),
        "valid_patches": sum(1 for r in all_rows if r["valid_patch"]),
        "applied_patches": sum(1 for r in all_rows if r["applied_patch"]),
        "existing_tests_passed": sum(1 for r in all_rows if r["existing_tests_passed"]),
        "official_docker_executed": sum(1 for r in all_rows if r["official_docker_executed"]),
        "resolved_official_f2p": sum(1 for r in all_rows if r["resolved_official_f2p"]),
        "mean_patch_gold_file_coverage": round(sum(r["patch_gold_file_coverage"] for r in all_rows) / n, 4),
        "multifile_patch_complete_count": sum(1 for r in mf_rows if r["multifile_patch_complete"]),
        "mean_model_calls": round(sum(r["model_calls"] for r in all_rows) / n, 2),
        "mean_prompt_tokens": round(sum(r["total_prompt_tokens"] for r in all_rows) / n, 1),
        "mean_completion_tokens": round(sum(r["total_completion_tokens"] for r in all_rows) / n, 1),
        "split_total_cost_usd": round(sum(r["task_cost_usd"] for r in all_rows), 6),
        "mean_cost_per_task_usd": round(sum(r["task_cost_usd"] for r in all_rows) / n, 6),
        "mean_wall_s": round(sum(r["workflow_wall_s"] for r in all_rows) / n, 1),
        "campaign_cumulative_cost_usd": s_end.total_cost_usd,
        "campaign_remaining_safe_budget_usd": s_end.remaining_safe_budget_usd,
    }
    (CAMP_CLAUDE / f"{args.split}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (CAMP_CLAUDE / f"{args.split}_results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"\n=== {args.split.upper()} SUMMARY ({n} tasks) ===\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
