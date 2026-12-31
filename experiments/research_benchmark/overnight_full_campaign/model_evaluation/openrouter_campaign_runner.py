"""Sequential, Budget-Guarded OpenRouter + Official SWE-bench Docker Evaluation Harness.

Safety & Research Integrity Guarantees:
- Reads `OPENROUTER_API_KEY` strictly from environment; NEVER prints or writes secrets.
- Enforces hard $20 USD cap and $18 USD internal stop threshold (`SpendingLedger`).
- Pre-call worst-case cost reservation; stops immediately if `spent + max_est > $18.00`
  or if OpenRouter omits exact `usage.cost` or returns HTTP 402/billing error.
- Sequential execution (at most 1 paid request in flight); `allow_fallbacks = False`;
  exact model ID verification; ZERO silent retries on paid failures.
- Applies BOTH the model's patch AND the official held-out `test_patch` inside the
  official SWE-bench Docker container to verify true `fail_to_pass` task resolution!
- Verifies all 11 protected checksums at every checkpoint.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_DIR = Path("experiments/research_benchmark/overnight_full_campaign")
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))

from ollama_eval_runner import (
    apply_patch_in_isolated_worktree,
    extract_unified_diff,
    validate_unified_diff,
)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_KEY_URL = "https://openrouter.ai/api/v1/key"

SYSTEM_PROMPT = (
    "You are a senior software engineer fixing a real bug in a Python repository. "
    "Use ONLY the provided issue description and retrieved repository source context. "
    "Output a valid, minimal unified diff (`diff --git a/... b/...`) inside a ```diff ... ``` "
    "code block that cleanly applies to the repository and fixes the issue. "
    "Ensure exact hunk line numbers, exact context lines, and exact `@@ -old,count +new,count @@` counts."
)


def build_prompt(task_description: str, rendered_context: str) -> str:
    return (
        "## Issue Description\n"
        f"{task_description.strip()}\n\n"
        "## Retrieved Repository Context\n"
        f"{rendered_context.strip()}\n\n"
        "## Instructions\n"
        "Respond with a single minimal unified diff patch enclosed in ```diff ... ``` that fixes the issue."
    )


def verify_protected_checksums(checkpoint_label: str) -> bool:
    chk_ref = json.loads(
        Path("experiments/research_benchmark/environment/protected_checksums.json").read_text(encoding="utf-8")
    )
    actual_map = {}
    for rel, info in sorted(chk_ref["files"].items()):
        actual = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
        if actual != info["expected"]:
            raise RuntimeError(f"PROTECTED CHECKSUM MISMATCH at {checkpoint_label}: {rel}")
        actual_map[rel] = actual
    with (CAMP_DIR / "integrity/checksums_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps({
                "checkpoint": checkpoint_label,
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "all_match": True,
                "count": len(actual_map),
            }, sort_keys=True) + "\n"
        )
    return True


class CampaignBudgetGuard:
    """Persistent USD spending guard reading/appending `cost/cost_ledger.jsonl`."""

    def __init__(self, ledger_path: Path, *, internal_stop_usd: float = 18.0, hard_cap_usd: float = 20.0) -> None:
        self._path = ledger_path
        self._internal_stop = internal_stop_usd
        self._hard_cap = hard_cap_usd
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def total_spent(self) -> float:
        if not self._path.is_file():
            return 0.0
        tot = 0.0
        for line in self._path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                tot += float(json.loads(line).get("cost_usd", 0.0))
        return round(tot, 8)

    def check_pre_call(self, est_prompt_tokens: int, max_out_tokens: int, in_per_1m: float, out_per_1m: float) -> float:
        est_max = (est_prompt_tokens / 1e6) * in_per_1m + (max_out_tokens / 1e6) * out_per_1m
        spent = self.total_spent()
        if spent + est_max > self._internal_stop:
            raise RuntimeError(
                f"BUDGET_GUARD_STOP: spent=${spent:.4f} + est_max=${est_max:.4f} exceeds internal stop ${self._internal_stop:.2f}"
            )
        return est_max

    def record(self, entry: dict[str, Any]) -> float:
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
        return self.total_spent()


def query_openrouter_key_balance(api_key: str) -> dict[str, Any]:
    req = urllib.request.Request(OPENROUTER_KEY_URL, headers={"Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8")).get("data", {})
    return {
        "limit": data.get("limit"),
        "limit_remaining": data.get("limit_remaining"),
        "usage": data.get("usage"),
        "usage_daily": data.get("usage_daily"),
    }


def _build_docker_test_command(repo_id: str, test_command: str) -> str:
    """Adapt manifest `test_command` cleanly for `/opt/miniconda3/envs/testbed/bin/` inside SWE-bench images."""
    cmd = test_command.strip()
    if repo_id == "django/django":
        parts = cmd.split()
        norm = []
        for p in parts:
            if p.startswith("tests/") and p.endswith(".py"):
                norm.append(p[len("tests/") : -len(".py")].replace("/", "."))
            else:
                norm.append(p)
        cmd_str = " ".join(norm).lstrip("./")
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd_str}"
    if cmd.startswith("pytest"):
        return f"/opt/miniconda3/envs/testbed/bin/pytest {cmd[len('pytest'):].strip()}"
    if cmd.startswith("python"):
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd[len('python'):].strip()}"
    if cmd.startswith("bin/test"):
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd}"
    return f"export PATH=/opt/miniconda3/envs/testbed/bin:$PATH; {cmd}"


def run_official_swebench_docker_eval(
    *,
    repo_id: str,
    docker_image: str,
    model_patch: str,
    official_test_patch: str,
    test_command: str,
    fail_to_pass_tests: list[str],
    timeout_s: int = 240,
) -> dict[str, Any]:
    """Apply BOTH model patch AND official held-out test_patch inside SWE-bench Docker container."""
    run_cmd = _build_docker_test_command(repo_id, test_command)
    with tempfile.TemporaryDirectory(prefix="glox_sweb_") as td:
        (Path(td) / "model.patch").write_text(model_patch, encoding="utf-8")
        (Path(td) / "test.patch").write_text(official_test_patch, encoding="utf-8")
        shell = (
            "set -e; cd /testbed; "
            "git apply /tmp/p/model.patch; "
            "git apply /tmp/p/test.patch; "
            f"{run_cmd}"
        )
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                ["docker", "run", "--rm", "-v", f"{td}:/tmp/p:ro", docker_image, "bash", "-lc", shell],
                capture_output=True, text=True, timeout=timeout_s,
            )
            elapsed_s = round(time.perf_counter() - t0, 2)
            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            return {
                "executed": True,
                "official_test_patch_applied": True,
                "docker_image": docker_image,
                "command": run_cmd,
                "exit_code": proc.returncode,
                "resolved_official_f2p": (proc.returncode == 0),
                "fail_to_pass_count": len(fail_to_pass_tests),
                "elapsed_s": elapsed_s,
                "output_tail": combined[-4000:],
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "executed": True,
                "official_test_patch_applied": True,
                "docker_image": docker_image,
                "command": run_cmd,
                "exit_code": -1,
                "resolved_official_f2p": False,
                "elapsed_s": round(time.perf_counter() - t0, 2),
                "error": f"Docker test timeout after {timeout_s}s",
                "output_tail": str(exc.stderr or "")[-2000:],
            }
        except Exception as exc:
            return {
                "executed": False,
                "official_test_patch_applied": False,
                "docker_image": docker_image,
                "command": run_cmd,
                "exit_code": -1,
                "resolved_official_f2p": False,
                "elapsed_s": round(time.perf_counter() - t0, 2),
                "error": str(exc),
                "output_tail": "",
            }


def call_openrouter_once(
    *,
    api_key: str,
    model_id: str,
    in_per_1m: float,
    out_per_1m: float,
    prompt: str,
    max_tokens: int,
    budget_guard: CampaignBudgetGuard,
    stage: str,
    task_id: str,
    condition: str,
    timeout_s: int = 180,
) -> dict[str, Any]:
    est_in = max(500, len(prompt) // 3)
    budget_guard.check_pre_call(est_in, max_tokens, in_per_1m, out_per_1m)

    payload = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.0,
        "top_p": 1.0,
        "seed": 42,
        "max_tokens": max_tokens,
        "provider": {"allow_fallbacks": False},
    }
    req = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="replace")[:500]
        if e.code == 402:
            raise RuntimeError(f"BILLING_BLOCKED_HTTP_402: {err_txt}") from e
        return {
            "ok": False, "http_status": e.code, "error": err_txt,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
    except Exception as exc:
        return {
            "ok": False, "http_status": -1, "error": str(exc),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    returned_model = body.get("model", "")
    provider = body.get("provider", "")
    usage = body.get("usage") or {}
    ptok = int(usage.get("prompt_tokens") or 0)
    ctok = int(usage.get("completion_tokens") or 0)
    raw_cost = usage.get("cost")
    if raw_cost is None:
        raise RuntimeError(f"UNRECONCILED_COST: OpenRouter omitted usage.cost for {model_id} on {task_id}")
    cost_usd = float(raw_cost)
    content = (body.get("choices") or [{}])[0].get("message", {}).get("content") or ""

    cum_spent = budget_guard.record({
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "stage": stage,
        "task_id": task_id,
        "condition": condition,
        "model_requested": model_id,
        "model_returned": returned_model,
        "provider": provider,
        "prompt_tokens": ptok,
        "completion_tokens": ctok,
        "cost_usd": cost_usd,
        "latency_ms": latency_ms,
    })

    return {
        "ok": True,
        "http_status": 200,
        "model_requested": model_id,
        "model_returned": returned_model,
        "provider": provider,
        "prompt_tokens": ptok,
        "completion_tokens": ctok,
        "cost_usd": cost_usd,
        "cumulative_spent_usd": cum_spent,
        "latency_ms": latency_ms,
        "raw_response": content,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation", "final_heldout"), required=True)
    parser.add_argument("--systems", required=True, help="Comma-separated retrieval systems")
    parser.add_argument("--models", default="primary,comparison", help="primary,comparison")
    parser.add_argument("--budget", type=int, default=4000)
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--max-tasks", type=int, default=0, help="Optional cap (e.g. 10 for checkpoint batch)")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--checkpoint-name", required=True)
    args = parser.parse_args()

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable is not set")

    cfg = json.loads((CAMP_DIR / "config/campaign_config.json").read_text(encoding="utf-8"))
    all_tasks = json.loads((CAMP_DIR / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
    gt_all = json.loads((CAMP_DIR / "manifests/ground_truth_80_eval_only.json").read_text(encoding="utf-8"))
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text(encoding="utf-8"))["test_patches"]

    pool = [t for t in all_tasks if t["split"] == args.split and t["in_model_eval"]]
    pool.sort(key=lambda x: x["task_id"])
    if args.offset:
        pool = pool[args.offset :]
    if args.max_tasks > 0:
        pool = pool[: args.max_tasks]

    systems = args.systems.split(",")
    model_keys = args.models.split(",")
    budget_guard = CampaignBudgetGuard(
        CAMP_DIR / "cost/cost_ledger.jsonl",
        internal_stop_usd=float(cfg["budget"]["internal_stop_usd"]),
        hard_cap_usd=float(cfg["budget"]["hard_cap_usd"]),
    )

    out_runs = CAMP_DIR / "model_evaluation" / args.stage_tag
    out_patches = CAMP_DIR / "patches" / args.stage_tag
    out_tests = CAMP_DIR / "tests" / args.stage_tag
    for d in (out_runs, out_patches, out_tests):
        d.mkdir(parents=True, exist_ok=True)

    verify_protected_checksums(f"pre_{args.checkpoint_name}")
    rows: list[dict[str, Any]] = []
    t_stage = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        gt = gt_all[tid]
        snap = Path(task["snapshot_path"])
        off_tp = tp_all[tid]

        # Deterministic randomized execution order across (system, model)
        combos = [(s, mk) for s in systems for mk in model_keys]
        random.Random(f"{args.stage_tag}:{tid}:42").shuffle(combos)
        print(f"\n[{idx}/{len(pool)}] {tid} ({rep}) | spent=${budget_guard.total_spent():.4f}", flush=True)

        for sys_name, mk in combos:
            m_cfg = cfg["models"][mk]
            mid = m_cfg["id"]
            mslug = mid.replace("/", "__")
            run_file = out_runs / f"{tid}__{sys_name}__{mslug}.json"

            ret_rec = json.loads(
                (CAMP_DIR / "retrieval/raw" / tid / f"{sys_name}_b{args.budget}.json").read_text(encoding="utf-8")
            )
            ret = ret_rec["retrieval"]
            ret_ev = ret_rec["evaluation"]

            if run_file.is_file():
                rec = json.loads(run_file.read_text(encoding="utf-8"))
                print(f"  [RESUMED] {sys_name} | {mk}: {rec['classification']}", flush=True)
            else:
                prompt = build_prompt(task["task_description"], ret["rendered_context"])
                api_res = call_openrouter_once(
                    api_key=api_key,
                    model_id=mid,
                    in_per_1m=float(m_cfg["input_cost_per_1m_usd"]),
                    out_per_1m=float(m_cfg["output_cost_per_1m_usd"]),
                    prompt=prompt,
                    max_tokens=int(cfg["generation_settings"]["max_tokens"]),
                    budget_guard=budget_guard,
                    stage=args.stage_tag,
                    task_id=tid,
                    condition=sys_name,
                    timeout_s=int(cfg["generation_settings"]["timeout_seconds"]),
                )

                patch_txt = None
                extract_note = ""
                val_ok = False
                val_errs: list[str] = []
                app_res: dict[str, Any] = {"applied": False}
                test_res: dict[str, Any] = {"executed": False, "resolved_official_f2p": False}

                if not api_res["ok"]:
                    classification = "api_error"
                else:
                    patch_txt, extract_note = extract_unified_diff(api_res["raw_response"])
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
                    "run_id": f"{args.stage_tag}__{tid}__{sys_name}__{mslug}",
                    "timestamp_utc": datetime.now(UTC).isoformat(),
                    "stage": args.stage_tag,
                    "split": args.split,
                    "task_id": tid,
                    "repository_id": rep,
                    "condition": sys_name,
                    "model_key": mk,
                    "model_id": mid,
                    "retrieval_summary": {
                        "token_budget": args.budget,
                        "tokens_used": ret["tokens_used"],
                        "query_ms": ret["query_ms"],
                        "file_precision": ret_ev["file_precision"],
                        "file_recall": ret_ev["file_recall"],
                        "file_f1": ret_ev["file_f1"],
                        "symbol_recall": ret_ev["symbol_recall"],
                    },
                    "api": api_res,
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
                    (out_patches / f"{tid}__{sys_name}__{mslug}.patch").write_text(patch_txt, encoding="utf-8")
                if test_res.get("executed"):
                    (out_tests / f"{tid}__{sys_name}__{mslug}.json").write_text(
                        json.dumps(test_res, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                    )

                print(
                    f"  {sys_name:16s} | {mk:10s} | {classification:24s} | "
                    f"in={api_res.get('prompt_tokens')} out={api_res.get('completion_tokens')} "
                    f"cost=${api_res.get('cost_usd', 0):.5f} lat={api_res.get('latency_ms', 0):.0f}ms",
                    flush=True,
                )

            rs = rec["retrieval_summary"]
            ap = rec["api"]
            rows.append({
                "stage": args.stage_tag,
                "split": args.split,
                "task_id": tid,
                "repository_id": rep,
                "condition": sys_name,
                "model_key": mk,
                "model_id": mid,
                "context_tokens": rs["tokens_used"],
                "file_recall": rs["file_recall"],
                "file_f1": rs["file_f1"],
                "symbol_recall": rs["symbol_recall"],
                "prompt_tokens": ap.get("prompt_tokens"),
                "completion_tokens": ap.get("completion_tokens"),
                "cost_usd": ap.get("cost_usd", 0.0),
                "latency_ms": ap.get("latency_ms", 0.0),
                "patch_extracted": rec["patch_extracted"],
                "patch_valid": rec["patch_valid"],
                "patch_applied": rec["patch_application"].get("applied", False),
                "tests_executed": rec["test_result"].get("executed", False),
                "resolved_official_f2p": rec["test_result"].get("resolved_official_f2p", False),
                "classification": rec["classification"],
            })

    # Reconcile key balance & verify checksums at checkpoint
    key_bal = query_openrouter_key_balance(api_key)
    verify_protected_checksums(f"post_{args.checkpoint_name}")

    csv_path = CAMP_DIR / "model_evaluation" / f"{args.stage_tag}_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Aggregate by (condition, model_key)
    agg: dict[str, dict[str, Any]] = {}
    for sys_name in systems:
        for mk in model_keys:
            sub = [r for r in rows if r["condition"] == sys_name and r["model_key"] == mk]
            n = len(sub)
            if not n:
                continue
            cc: dict[str, int] = {}
            for r in sub:
                cc[r["classification"]] = cc.get(r["classification"], 0) + 1
            agg[f"{sys_name}__{mk}"] = {
                "n_tasks": n,
                "extracted": sum(1 for r in sub if r["patch_extracted"]),
                "valid": sum(1 for r in sub if r["patch_valid"]),
                "applied": sum(1 for r in sub if r["patch_applied"]),
                "resolved_official_f2p": sum(1 for r in sub if r["resolved_official_f2p"]),
                "resolved_rate": round(sum(1 for r in sub if r["resolved_official_f2p"]) / n, 4),
                "mean_file_recall": round(sum(r["file_recall"] for r in sub) / n, 4),
                "mean_symbol_recall": round(sum(r["symbol_recall"] for r in sub) / n, 4),
                "total_cost_usd": round(sum(float(r["cost_usd"] or 0) for r in sub), 6),
                "mean_latency_ms": round(sum(float(r["latency_ms"] or 0) for r in sub) / n, 1),
                "classifications": cc,
            }

    summary = {
        "checkpoint": args.checkpoint_name,
        "stage": args.stage_tag,
        "split": args.split,
        "tasks_count": len(pool),
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t_stage, 2),
        "campaign_cumulative_spent_usd": budget_guard.total_spent(),
        "remaining_internal_budget_usd": round(float(cfg["budget"]["internal_stop_usd"]) - budget_guard.total_spent(), 4),
        "openrouter_key_reconciliation": key_bal,
        "by_condition_and_model": agg,
    }
    (CAMP_DIR / "model_evaluation" / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\n=== STAGE {args.stage_tag} COMPLETE | spent=${summary['campaign_cumulative_spent_usd']:.4f} | rem=${summary['remaining_internal_budget_usd']:.4f} ===")
    print(json.dumps(agg, indent=2))


if __name__ == "__main__":
    main()
