"""Multi-Repository Ablation Study for Frozen `v28-research-candidate-01` (40 Tasks x 12 Repos x 7 Variants x 2 Budgets = 560 Runs).

Uses ONLY `development` (20) + `validation` (20) splits (keeps `final_heldout` 40 untouched by ablations)
and reuses the existing read-only SQLite indexes in `retrieval/indexes/<tid>/`.
"""

from __future__ import annotations

import csv
import gc
import json
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_DIR = Path("experiments/research_benchmark/overnight_full_campaign")
sys.path.insert(0, str((CAMP_DIR / "retrieval").resolve()))

from graphlox.product.v28_candidate import CandidateV28Config, CandidateV28Engine
from run_retrieval_80 import evaluate_retrieval

BUDGETS = (2000, 4000)

ABLATION_CONFIGS: dict[str, CandidateV28Config] = {
    "v28_full": CandidateV28Config(),
    "no_graph_expansion": CandidateV28Config(enable_graph_expansion=False),
    "no_literals": CandidateV28Config(enable_literals=False),
    "no_evidence_weighting": CandidateV28Config(enable_evidence_weighting=False),
    "no_hub_damping": CandidateV28Config(enable_hub_damping=False),
    "no_diversity_packing": CandidateV28Config(enable_diversity_packing=False),
    "no_v28_attenuations": CandidateV28Config(
        enable_budget_adaptive_graph=False,
        enable_vendor_attenuation=False,
        enable_non_prod_attenuation=False,
    ),
}


def main() -> None:
    tasks = [
        t for t in json.loads((CAMP_DIR / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
        if t["split"] in ("development", "validation")
    ]
    gt_all = json.loads((CAMP_DIR / "manifests/ground_truth_80_eval_only.json").read_text(encoding="utf-8"))
    idx_root = CAMP_DIR / "retrieval/indexes"

    rows: list[dict[str, Any]] = []
    t0_all = time.perf_counter()

    for i, task in enumerate(tasks, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        sp = task["split"]
        snap = Path(task["snapshot_path"])
        desc = task["task_description"]
        gt = gt_all[tid]
        eng = CandidateV28Engine(snap, state_dir=idx_root / tid)
        # Warm file_hashes cache once so per-variant query_ms is apples-to-apples
        eng._get_file_hashes_cached()

        for vname, cfg in ABLATION_CONFIGS.items():
            for b in BUDGETS:
                tq = time.perf_counter()
                ctx = eng.context(desc, token_budget=b, config_override=cfg)
                q_ms = round((time.perf_counter() - tq) * 1000.0, 2)
                ret = {
                    "token_budget": b,
                    "tokens_used": ctx["tokens_used"],
                    "selected_files": ctx["selected_files"],
                    "selected_snippets": ctx["selected_snippets"],
                    "rendered_context": ctx["rendered_context"],
                }
                ev = evaluate_retrieval(ret, gt)
                rows.append({
                    "task_id": tid,
                    "repository_id": rep,
                    "split": sp,
                    "variant": vname,
                    "token_budget": b,
                    "tokens_used": ctx["tokens_used"],
                    "query_ms": q_ms,
                    "file_precision": ev["file_precision"],
                    "file_recall": ev["file_recall"],
                    "file_f1": ev["file_f1"],
                    "symbol_recall": ev["symbol_recall"],
                    "symbol_f1": ev["symbol_f1"],
                    "irrelevant_files_count": ev["irrelevant_files_count"],
                })
        del eng
        gc.collect()
        if i % 10 == 0 or i == len(tasks):
            print(f"  Ablation progress: {i}/{len(tasks)} tasks ({time.perf_counter() - t0_all:.1f}s)", flush=True)

    out_dir = CAMP_DIR / "ablations"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "ablation_40tasks.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "n_tasks": len(tasks),
        "splits": ["development", "validation"],
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t0_all, 2),
        "by_budget": defaultdict(dict),
    }
    for b in BUDGETS:
        base_rows = [r for r in rows if r["variant"] == "v28_full" and r["token_budget"] == b]
        base_rec = sum(r["file_recall"] for r in base_rows) / len(base_rows)
        base_f1 = sum(r["file_f1"] for r in base_rows) / len(base_rows)
        base_sym = sum(r["symbol_recall"] for r in base_rows) / len(base_rows)
        for vname in ABLATION_CONFIGS:
            sub = [r for r in rows if r["variant"] == vname and r["token_budget"] == b]
            n = len(sub)
            rec = sum(r["file_recall"] for r in sub) / n
            f1 = sum(r["file_f1"] for r in sub) / n
            prec = sum(r["file_precision"] for r in sub) / n
            sym = sum(r["symbol_recall"] for r in sub) / n
            qms = sum(r["query_ms"] for r in sub) / n
            summary["by_budget"][str(b)][vname] = {
                "n_tasks": n,
                "mean_file_precision": round(prec, 4),
                "mean_file_recall": round(rec, 4),
                "delta_file_recall_vs_full": round(rec - base_rec, 4),
                "mean_file_f1": round(f1, 4),
                "delta_file_f1_vs_full": round(f1 - base_f1, 4),
                "mean_symbol_recall": round(sym, 4),
                "delta_symbol_recall_vs_full": round(sym - base_sym, 4),
                "mean_query_ms": round(qms, 2),
            }

    (out_dir / "ablation_40tasks_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\n=== ABLATIONS COMPLETE: {len(rows)} runs in {summary['elapsed_s']}s ===")
    for b in BUDGETS:
        print(f"\nBudget {b}:")
        for vname, m in summary["by_budget"][str(b)].items():
            print(
                f"  {vname:24s} | Rec={m['mean_file_recall']*100:5.2f}% ({m['delta_file_recall_vs_full']*100:+5.2f}pp) "
                f"| F1={m['mean_file_f1']:.4f} ({m['delta_file_f1_vs_full']:+.4f}) "
                f"| Sym={m['mean_symbol_recall']*100:5.2f}% | Q={m['mean_query_ms']:6.1f}ms"
            )


if __name__ == "__main__":
    main()
