"""Phase 5 & Phase 6 Matched Baseline Experiment Runner — BM25 vs Frozen GraphLox v3.2.0.

SCIENTIFIC CONTROL:
  System A (`bm25`): Pure BM25 lexical retrieval (graph expansion, literals, hub damping,
                     non-prod attenuation, and diversity packing OFF) + Claude Sonnet 5.6.
  System B (`v32`):  Frozen GraphLox v3.2.0 (`V32RetrievalRefiner` + 5-tier context +
                     MultiFilePlanner + TestFileWritePolicy) + Claude Sonnet 5.6.

IDENTICAL ACROSS BOTH ARMS:
  - Exact same task IDs, repository snapshots, issue descriptions, and token budgets.
  - Exact same model (`claude-sonnet-5-6`), `BudgetGuardedAnthropicCaller`, `TestFileWritePolicy`,
    `ValidationEngine`, and `run_swebench_docker_eval_v32` (per-test F2P + P2P regression evaluator).
  - Verifies all 41 prior protected checksums + all 7 frozen GraphLox v3.2.0 checksums before start.
  - Supports `--dry-run` (zero paid API calls) for offline protocol verification.
  - Requires explicit `--approve-spend-usd` > 0 to make live Anthropic API calls.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_CLAUDE = Path("experiments/research_benchmark/claude_sonnet_56_evaluation")
CAMP_REL = Path("experiments/research_benchmark/v32_final_release")

sys.path.insert(0, str(Path("src").resolve()))
sys.path.insert(0, str(CAMP_CLAUDE.resolve()))

from anthropic_budget_adapter import BudgetGuardedAnthropicCaller, LOCKED_MODEL_ID, SONNET_56_PRICING
from graphlox.live_eval.spending import SpendingLimitConfig, SpendingLimitExceededError
from graphlox.product.v30_coding_intelligence.repository_explorer import ExplorationBundle, RepositoryExplorer
from graphlox.product.v32_bottleneck_corrections import (
    TestFileWriteMode,
    V32_VERSION,
    V32CandidateOrchestrator,
    V32OrchestratorConfig,
    run_swebench_docker_eval_v32,
)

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


def verify_all_48_checksums() -> None:
    """Verify all 41 prior protected/frozen checksums + all 7 frozen v3.2.0 checksums."""
    checks = [
        ("protected", "experiments/research_benchmark/environment/protected_checksums.json", True),
        ("v2.8", "experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json", False),
        ("v28-CR", "experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json", False),
        ("v2.9", "experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json", False),
        ("v3.0", "experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json", False),
        ("v3.1", "experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json", False),
        ("v3.2.0", "experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json", False),
    ]
    for label, p, nested in checks:
        d = json.loads(Path(p).read_text())
        for rel, val in sorted(d["files"].items()):
            exp = val["expected"] if nested else val
            act = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
            assert act == exp, f"CHECKSUM MISMATCH ({label}): {rel}"


class BM25MatchedOrchestrator(V32CandidateOrchestrator):
    """System A: Identical to `V32CandidateOrchestrator` EXCEPT Step 2 uses pure lexical BM25."""

    def _explore_v32(
        self,
        explorer: RepositoryExplorer,
        issue_description: str,
        analysis: Any,
        token_budget: int,
    ) -> ExplorationBundle:
        explorer.retrieval_calls += 1
        cfg_bm25 = replace(
            explorer.engine._config,
            enable_graph_expansion=False,
            enable_literals=False,
            enable_evidence_weighting=False,
            enable_hub_damping=False,
            enable_diversity_packing=False,
            enable_vendor_attenuation=False,
            enable_non_prod_attenuation=False,
        )
        res = explorer.engine.context(
            issue_description, token_budget=token_budget, config_override=cfg_bm25
        )
        return ExplorationBundle(
            selected_files=list(res["selected_files"]),
            related_test_files=[],
            graph_relationships=[],
            symbol_blocks=[],
            rendered_context=res["rendered_context"],
            tokens_used=int(res["tokens_used"]),
            retrieval_calls=explorer.retrieval_calls,
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("development", "validation", "held_out"), required=True)
    parser.add_argument("--arm", choices=("bm25", "v32", "both"), default="both")
    parser.add_argument("--token-budget", type=int, default=3200)
    parser.add_argument("--max-tasks", type=int, default=5)
    parser.add_argument("--approve-spend-usd", type=float, default=0.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    verify_all_48_checksums()
    if not args.dry_run and args.approve_spend_usd <= 0.0:
        raise SystemExit(
            "REFUSED: Live API execution requires explicit --approve-spend-usd > 0 (or pass --dry-run)."
        )

    all_tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())
    tp_all = json.loads(Path("research/phase4_execution/swebench_test_patches.json").read_text())["test_patches"]

    if args.split == "development":
        pool = [t for t in all_tasks if t["task_id"] in FROZEN_DEV5_TASKS]
    elif args.split == "validation":
        pool = [t for t in all_tasks if t["task_id"] in FROZEN_VAL5_TASKS]
    else:
        pool = [t for t in all_tasks if t["split"] == "held_out"]
    pool.sort(key=lambda x: x["task_id"])
    pool = pool[: args.max_tasks]

    arms = ("bm25", "v32") if args.arm == "both" else (args.arm,)
    if args.dry_run:
        print(
            f"[DRY-RUN OK] 48/48 checksums verified | version={V32_VERSION} | split={args.split} "
            f"| tasks={len(pool)} | arms={arms} | budget={args.token_budget} | $0.00 spent."
        )
        for t in pool:
            print(f"  - {t['task_id']} ({t['repository_id']}) -> {len(gt_all[t['task_id']]['expected_files_evaluation_only'])} gold files")
        return

    out_root = CAMP_REL / "phase5_matched_ab" / args.split
    out_root.mkdir(parents=True, exist_ok=True)
    ledger_path = CAMP_REL / "phase5_matched_ab" / "api_usage_ledger.jsonl"
    base_cache_dir = CAMP_REL / "phase5_matched_ab" / "docker_base_cache"

    pricing = SpendingLimitConfig(
        max_usd_per_run=SONNET_56_PRICING.max_usd_per_run,
        max_cumulative_usd=args.approve_spend_usd,
        input_cost_per_1m_usd=SONNET_56_PRICING.input_cost_per_1m_usd,
        output_cost_per_1m_usd=SONNET_56_PRICING.output_cost_per_1m_usd,
        cache_read_cost_per_1m_usd=SONNET_56_PRICING.cache_read_cost_per_1m_usd,
        cache_creation_cost_per_1m_usd=SONNET_56_PRICING.cache_creation_cost_per_1m_usd,
    )
    llm = BudgetGuardedAnthropicCaller(
        ledger_path=ledger_path,
        model_id=LOCKED_MODEL_ID,
        pricing=pricing,
        hard_credit_usd=args.approve_spend_usd,
    )

    cfg = V32OrchestratorConfig(
        exploration_token_budget=args.token_budget,
        plan_expansion_budget=1200,
        plan_max_tokens=900,
        max_revisions=2,
        implement_max_tokens=1280,
        run_existing_docker_tests=True,
        docker_timeout_s=180,
        test_file_write_mode=TestFileWriteMode.PRODUCTION_ONLY_REJECT,
    )
    orchs = {
        "bm25": BM25MatchedOrchestrator(cfg),
        "v32": V32CandidateOrchestrator(cfg),
    }

    for task in pool:
        tid = task["task_id"]
        rep = task["repository_id"]
        gt = gt_all[tid]
        for arm in arms:
            rf = out_root / f"{tid}__{arm}.json"
            if rf.is_file():
                continue
            if not llm.can_afford_task(0.25):
                print(f"[BUDGET STOP] Stopping before {tid} ({arm}).")
                return
            llm.set_context(task_id=f"{tid}__{arm}", split=args.split)
            try:
                state = orchs[arm].run(
                    task_id=tid,
                    repository_id=rep,
                    snapshot_path=Path(task["snapshot_path"]),
                    issue_description=task["task_description"],
                    llm_call=llm,
                    state_dir=CAMP_OLD / "retrieval/indexes" / tid,
                    docker_image=gt["docker_image"],
                    base_test_command=gt["test_command"],
                )
            except SpendingLimitExceededError as exc:
                print(f"[SPENDING GUARD] {exc}")
                return

            official = {"executed": False, "resolved_official_f2p": False}
            if state.best_patch:
                official = run_swebench_docker_eval_v32(
                    task_id=tid,
                    repo_id=rep,
                    docker_image=gt["docker_image"],
                    model_patch=state.best_patch,
                    official_test_patch=tp_all[tid],
                    test_command=gt["test_command"],
                    fail_to_pass_tests=gt["fail_to_pass_tests"],
                    base_cache_dir=base_cache_dir,
                )
            rec = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "arm": arm,
                "version": V32_VERSION,
                "model": LOCKED_MODEL_ID,
                "task_id": tid,
                "split": args.split,
                "official_verification": official,
                "workflow_state": state.to_dict(),
            }
            rf.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
