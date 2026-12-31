"""GraphLox v3.1 Controlled Model Context & Coding Capability Benchmark Runner.

Supports cleanly isolated experimental modes without touching any frozen research layer:
  - `v30_ctx8192`  : Frozen v3.0 CodingOrchestrator with identical config, ONLY `num_ctx=8192` (Phase 3).
  - `v31_ordering` : Isolated v3.1 candidate with 5-tier context ordering, `num_ctx=4096` (Phase 4).
  - `v31_multifile`: Isolated v3.1 candidate with multi-file reasoning + completeness check, `num_ctx=4096` (Phase 5).
  - `v31_combined` : Isolated v3.1 candidate combining 8192 ctx + 5-tier ordering + multi-file reasoning (Phase 6/7).

STRICT RESEARCH INTEGRITY:
  - Verifies all 35 frozen checksums (11 protected + v2.8 + v28-CR + v2.9 + v3.0) before execution.
  - Pre-official validation NEVER exposes or runs held-out SWE-bench `test_patch`.
  - Records memory usage (`ollama ps` size + RSS), per-call prompt/completion tokens, latency,
    valid/applied patches, existing base-repo test passes, multi-file completeness, and official F2P.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_V30 = Path("experiments/research_benchmark/v30_coding_intelligence_campaign")
CAMP_V31 = Path("experiments/research_benchmark/v31_model_context_campaign")

sys.path.insert(0, str(Path("src").resolve()))
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
sys.path.insert(0, str((CAMP_OLD / "model_evaluation").resolve()))

from graphlox.product.v30_coding_intelligence import CodingOrchestrator, OrchestratorConfig, V30_VERSION
from ollama_eval_runner import OLLAMA_GENERATE, warmup_and_verify_ollama
from openrouter_campaign_runner import run_official_swebench_docker_eval

MODEL_NAME = "qwen2.5-coder:7b"

# Exact frozen v3.0 / v2.9 Dev-5 and Val-5 task lists (all with verified local SWE-bench Docker images)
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


def verify_all_frozen_checksums(include_v31_frozen: bool = False) -> None:
    checks = [
        ("protected", "experiments/research_benchmark/environment/protected_checksums.json", True),
        ("v2.8", "experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json", False),
        ("v28-CR", "experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json", False),
        ("v2.9", "experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json", False),
        ("v3.0", "experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json", False),
    ]
    if include_v31_frozen:
        checks.append(
            ("v3.1", "experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json", False)
        )
    for label, p, nested in checks:
        d = json.loads(Path(p).read_text())
        for rel, val in sorted(d["files"].items()):
            exp = val["expected"] if nested else val
            act = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
            assert act == exp, f"CHECKSUM MISMATCH ({label}): {rel}"


def sample_ollama_memory() -> dict[str, Any]:
    """Capture actual Ollama model memory footprint and macOS free memory snapshot."""
    info: dict[str, Any] = {"ollama_size_gb": None, "ollama_context": None, "ollama_processor": None, "ollama_ps_raw": ""}
    try:
        out = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=10).stdout.strip()
        info["ollama_ps_raw"] = out
        for ln in out.splitlines()[1:]:
            if MODEL_NAME in ln:
                m_sz = re.search(r"([0-9.]+)\s*GB", ln)
                if m_sz:
                    info["ollama_size_gb"] = float(m_sz.group(1))
                m_ctx = re.search(r"\b(4096|8192|16384|32768)\b", ln)
                if m_ctx:
                    info["ollama_context"] = int(m_ctx.group(1))
                if "100% CPU" in ln:
                    info["ollama_processor"] = "100% CPU"
                elif "GPU" in ln:
                    info["ollama_processor"] = "GPU/Hybrid"
    except Exception:
        pass
    try:
        ps = subprocess.run(["ps", "-eo", "rss,comm"], capture_output=True, text=True, timeout=10).stdout
        ollama_rss_kb = sum(
            int(ln.split()[0]) for ln in ps.splitlines()[1:] if ln.strip() and "ollama" in ln.lower()
        )
        info["ollama_total_rss_mb"] = round(ollama_rss_kb / 1024.0, 1)
    except Exception:
        info["ollama_total_rss_mb"] = None
    return info


def make_ollama_caller(num_ctx: int) -> Any:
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
                "num_ctx": num_ctx,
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
            with urllib.request.urlopen(req, timeout=360) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return {
                "ok": True,
                "raw_response": body.get("response", ""),
                "prompt_tokens": body.get("prompt_eval_count") or 0,
                "completion_tokens": body.get("eval_count") or 0,
                "wall_s": round(time.perf_counter() - t0, 2),
                "num_ctx": num_ctx,
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": str(exc),
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "wall_s": round(time.perf_counter() - t0, 2),
                "num_ctx": num_ctx,
            }

    return _call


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


def build_orchestrator(mode: str, max_revisions: int) -> tuple[Any, str, int]:
    if mode == "v30_ctx8192":
        orch = CodingOrchestrator(
            OrchestratorConfig(
                exploration_token_budget=2000,
                plan_expansion_budget=600,
                max_revisions=max_revisions,
                implement_max_tokens=1024,
                run_existing_docker_tests=True,
                docker_timeout_s=180,
            )
        )
        return orch, f"{V30_VERSION}+ctx8192", 8192

    from graphlox.product.v31_context_investigation import (
        V31CodingOrchestrator,
        V31OrchestratorConfig,
        V31_VERSION,
    )

    if mode == "v31_ordering":
        orch = V31CodingOrchestrator(
            V31OrchestratorConfig(
                exploration_token_budget=2000,
                plan_expansion_budget=850,
                max_revisions=max_revisions,
                implement_max_tokens=1024,
                run_existing_docker_tests=True,
                docker_timeout_s=180,
                enable_5tier_ordering=True,
                enable_multifile_reasoning=False,
                preserve_primary_budget=True,
            )
        )
        return orch, f"{V31_VERSION}-ordering-ctx4096", 4096

    if mode == "v31_multifile":
        orch = V31CodingOrchestrator(
            V31OrchestratorConfig(
                exploration_token_budget=2000,
                plan_expansion_budget=850,
                max_revisions=max_revisions,
                implement_max_tokens=1024,
                run_existing_docker_tests=True,
                docker_timeout_s=180,
                enable_5tier_ordering=False,
                enable_multifile_reasoning=True,
                preserve_primary_budget=True,
            )
        )
        return orch, f"{V31_VERSION}-multifile-ctx4096", 4096

    if mode == "v31_combined":
        orch = V31CodingOrchestrator(
            V31OrchestratorConfig(
                exploration_token_budget=2600,
                plan_expansion_budget=1100,
                max_revisions=max_revisions,
                implement_max_tokens=1280,
                run_existing_docker_tests=True,
                docker_timeout_s=180,
                enable_5tier_ordering=True,
                enable_multifile_reasoning=True,
                preserve_primary_budget=True,
            )
        )
        return orch, f"{V31_VERSION}-combined-ctx8192", 8192

    raise ValueError(f"Unknown mode: {mode}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("v30_ctx8192", "v31_ordering", "v31_multifile", "v31_combined"), required=True)
    parser.add_argument("--split", choices=("development", "validation"), required=True)
    parser.add_argument("--stage-tag", required=True)
    parser.add_argument("--task-ids", default="")
    parser.add_argument("--max-tasks", type=int, default=5)
    parser.add_argument("--max-revisions", type=int, default=2)
    parser.add_argument("--verify-v31-frozen", action="store_true")
    args = parser.parse_args()

    verify_all_frozen_checksums(include_v31_frozen=args.verify_v31_frozen)
    orch, version_tag, num_ctx = build_orchestrator(args.mode, args.max_revisions)

    # Warm up Ollama with target num_ctx and capture actual loaded memory
    warmup = warmup_and_verify_ollama(model=MODEL_NAME, keep_alive="30m", timeout_s=300)
    llm = make_ollama_caller(num_ctx)
    _ = llm("Reply OK.", "Ping.", 4)
    mem_start = sample_ollama_memory()
    print(
        f"Mode={args.mode} | num_ctx={num_ctx} | warmup={warmup['warmup_elapsed_s']}s | "
        f"ollama_size={mem_start['ollama_size_gb']}GB rss={mem_start['ollama_total_rss_mb']}MB",
        flush=True,
    )

    all_tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text())["test_patches"]

    if args.task_ids:
        wanted = set(args.task_ids.split(","))
    else:
        wanted = set(FROZEN_DEV5_TASKS if args.split == "development" else FROZEN_VAL5_TASKS)
    pool = [t for t in all_tasks if t["task_id"] in wanted]
    pool.sort(key=lambda x: x["task_id"])
    pool = pool[: args.max_tasks]

    out_dir = CAMP_V31 / args.split / args.stage_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for idx, task in enumerate(pool, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        snap = Path(task["snapshot_path"])
        gt = gt_all[tid]
        rf = out_dir / f"{tid}__{args.mode}.json"

        if rf.is_file():
            rec = json.loads(rf.read_text())
            print(f"  [RESUMED] {tid}: {rec['final_classification']}", flush=True)
        else:
            print(f"\n[{idx}/{len(pool)}] Running {args.mode} (num_ctx={num_ctx}) on {tid} ({rep})...", flush=True)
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
            mem_now = sample_ollama_memory()

            gold_files = set(gt["expected_files_evaluation_only"])
            exp_files = set(state.exploration.get("selected_files") or [])
            plan_files = set(state.plan.get("verified_existing_files") or [])
            patched_files = set(_patched_files_from_diff(state.best_patch))
            frec = round(len(gold_files & exp_files) / max(1, len(gold_files)), 4)
            plan_hit = round(len(gold_files & plan_files) / max(1, len(gold_files)), 4)
            patch_gold_cov = round(len(gold_files & patched_files) / max(1, len(gold_files)), 4)
            is_multifile_task = len(gold_files) > 1
            multifile_complete = bool(patched_files and gold_files.issubset(patched_files))

            best_att = state.attempts[state.best_attempt_index] if state.best_attempt_index is not None else None
            valid_patch = bool(best_att and best_att.patch_valid)
            applied_patch = bool(best_att and best_att.patch_applied)
            ex_passed = bool(best_att and best_att.existing_tests_passed)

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
                "mode": args.mode,
                "version": version_tag,
                "num_ctx": num_ctx,
                "task_id": tid,
                "repository_id": rep,
                "split": args.split,
                "memory_sample": mem_now,
                "metrics": {
                    "issue_parse_ok": bool(state.issue_analysis.get("parse_ok")),
                    "file_recall": frec,
                    "plan_parse_ok": bool(state.plan.get("parse_ok")),
                    "plan_gold_file_recall": plan_hit,
                    "plan_verified_files_count": len(plan_files),
                    "plan_expanded_symbols": int(state.plan.get("expanded_symbol_blocks_count", 0)),
                    "attempts_count": len(state.attempts),
                    "valid_patch": valid_patch,
                    "applied_patch": applied_patch,
                    "existing_tests_passed": ex_passed,
                    "official_docker_executed": bool(official_res.get("executed")),
                    "resolved_official_f2p": bool(official_res.get("resolved_official_f2p")),
                    "is_multifile_task": is_multifile_task,
                    "patched_files_count": len(patched_files),
                    "patch_gold_file_coverage": patch_gold_cov,
                    "multifile_complete": multifile_complete,
                    "model_calls": state.model_calls,
                    "retrieval_calls": state.retrieval_calls,
                    "total_prompt_tokens": state.total_prompt_tokens,
                    "total_completion_tokens": state.total_completion_tokens,
                    "max_attempt_prompt_tokens": max((a.prompt_tokens for a in state.attempts), default=0),
                    "workflow_wall_s": state.total_wall_s,
                    "ollama_size_gb": mem_now.get("ollama_size_gb"),
                    "ollama_total_rss_mb": mem_now.get("ollama_total_rss_mb"),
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
                f"{final_cls} ({m['workflow_wall_s']:.0f}s, {m['ollama_size_gb']}GB)",
                flush=True,
            )

        m = rec["metrics"]
        rows.append({
            "task_id": tid,
            "repository_id": rep,
            "split": args.split,
            "mode": args.mode,
            "num_ctx": num_ctx,
            "final_classification": rec["final_classification"],
            **m,
        })

    n = len(rows)
    mf_rows = [r for r in rows if r["is_multifile_task"]]
    summary = {
        "stage": args.stage_tag,
        "mode": args.mode,
        "version": version_tag,
        "num_ctx": num_ctx,
        "split": args.split,
        "n_tasks": n,
        "n_multifile_tasks": len(mf_rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "issue_parse_rate": round(sum(1 for r in rows if r["issue_parse_ok"]) / n, 4),
        "mean_file_recall": round(sum(r["file_recall"] for r in rows) / n, 4),
        "plan_parse_rate": round(sum(1 for r in rows if r["plan_parse_ok"]) / n, 4),
        "mean_plan_gold_file_recall": round(sum(r["plan_gold_file_recall"] for r in rows) / n, 4),
        "mean_plan_verified_files": round(sum(r["plan_verified_files_count"] for r in rows) / n, 2),
        "valid_patches": sum(1 for r in rows if r["valid_patch"]),
        "applied_patches": sum(1 for r in rows if r["applied_patch"]),
        "existing_tests_passed": sum(1 for r in rows if r["existing_tests_passed"]),
        "official_docker_executed": sum(1 for r in rows if r["official_docker_executed"]),
        "resolved_official_f2p": sum(1 for r in rows if r["resolved_official_f2p"]),
        "mean_patch_gold_file_coverage": round(sum(r["patch_gold_file_coverage"] for r in rows) / n, 4),
        "multifile_complete_count": sum(1 for r in mf_rows if r["multifile_complete"]),
        "mean_model_calls": round(sum(r["model_calls"] for r in rows) / n, 2),
        "mean_retrieval_calls": round(sum(r["retrieval_calls"] for r in rows) / n, 2),
        "mean_prompt_tokens": round(sum(r["total_prompt_tokens"] for r in rows) / n, 1),
        "mean_completion_tokens": round(sum(r["total_completion_tokens"] for r in rows) / n, 1),
        "mean_wall_s": round(sum(r["workflow_wall_s"] for r in rows) / n, 1),
        "ollama_size_gb": mem_start.get("ollama_size_gb"),
        "peak_ollama_rss_mb": max((r["ollama_total_rss_mb"] or 0.0 for r in rows), default=0.0),
    }
    (CAMP_V31 / args.split / f"{args.stage_tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (CAMP_V31 / args.split / f"{args.stage_tag}_results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n=== {args.stage_tag} COMPLETE ===\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
