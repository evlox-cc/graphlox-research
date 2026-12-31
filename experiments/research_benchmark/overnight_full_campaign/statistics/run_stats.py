"""Formal Paired Statistical Analysis on N=80 Multi-Repository Retrieval Benchmark (Part 14).

Computes for every paired comparison (`v2.8 vs BM25`, `v2.8 vs v2.6`, `v2.8 vs v2.7`, `v2.7 vs BM25`):
- Mean, Median, Std for both systems and paired difference (B - A)
- 95% non-parametric bootstrap CI (B=5,000, seed=42)
- Two-sided Wilcoxon signed-rank test (`scipy.stats.wilcoxon`)
- Paired effect sizes: Cohen's d_z and rank-biserial correlation
- Win / Tie / Loss counts across paired tasks
- Holm-Bonferroni family-wise error correction across primary endpoint tests
- Full breakdowns: Overall (N=80), Dev (N=20), Validation (N=20), Final Held-Out (N=40), and Per-Repo (12 repos @ 4K)
"""

from __future__ import annotations

import csv
import json
import math
import random
import statistics
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scipy import stats

CAMP_DIR = Path("experiments/research_benchmark/overnight_full_campaign")
BUDGETS = (500, 1000, 2000, 4000, 8000)


def bootstrap_ci(diffs: list[float], *, n_boot: int = 5000, seed: int = 42) -> tuple[float, float]:
    if not diffs:
        return 0.0, 0.0
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot)]
    return round(lo, 4), round(hi, 4)


def paired_test(a_vals: list[float], b_vals: list[float]) -> dict[str, Any]:
    assert len(a_vals) == len(b_vals)
    n = len(a_vals)
    diffs = [b - a for a, b in zip(a_vals, b_vals)]
    wins = sum(1 for d in diffs if d > 1e-12)
    losses = sum(1 for d in diffs if d < -1e-12)
    ties = n - wins - losses
    mean_d = statistics.mean(diffs)
    std_d = statistics.stdev(diffs) if n > 1 else 0.0
    dz = (mean_d / std_d) if std_d > 1e-12 else 0.0
    ci_lo, ci_hi = bootstrap_ci(diffs)

    non_zero = [d for d in diffs if abs(d) > 1e-12]
    if len(non_zero) >= 5:
        w_stat, p_val = stats.wilcoxon(non_zero, alternative="two-sided", zero_method="wilcox")
        w_stat = float(w_stat)
        p_val = float(p_val)
        n_nz = len(non_zero)
        max_w = n_nz * (n_nz + 1) / 2.0
        # Rank-biserial r in [-1, 1] (positive means B > A)
        pos_ranks = sum(r for r, d in zip(stats.rankdata([abs(x) for x in non_zero]), non_zero) if d > 0)
        neg_ranks = max_w - pos_ranks
        rbc = (pos_ranks - neg_ranks) / max_w if max_w > 0 else 0.0
    else:
        w_stat, p_val, rbc = None, 1.0, 0.0

    return {
        "n_pairs": n,
        "mean_a": round(statistics.mean(a_vals), 4),
        "mean_b": round(statistics.mean(b_vals), 4),
        "median_a": round(statistics.median(a_vals), 4),
        "median_b": round(statistics.median(b_vals), 4),
        "mean_diff_b_minus_a": round(mean_d, 4),
        "ci95_diff": [ci_lo, ci_hi],
        "cohens_dz": round(dz, 4),
        "rank_biserial_r": round(rbc, 4),
        "wins_b": wins,
        "ties": ties,
        "losses_b": losses,
        "wilcoxon_stat": round(w_stat, 2) if w_stat is not None else None,
        "p_value_raw": round(p_val, 8) if p_val is not None else None,
    }


def holm_bonferroni(items: list[tuple[str, float]]) -> dict[str, float]:
    m = len(items)
    ordered = sorted(items, key=lambda x: x[1])
    adj: dict[str, float] = {}
    running_max = 0.0
    for idx, (key, p) in enumerate(ordered):
        val = min(1.0, p * (m - idx))
        running_max = max(running_max, val)
        adj[key] = round(running_max, 8)
    return adj


def main() -> None:
    csv_path = CAMP_DIR / "retrieval/retrieval_all_1600.csv"
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))

    # Index by (split, budget, condition, task_id)
    by_key: dict[tuple[str, int, str], dict[str, dict[str, float]]] = defaultdict(dict)
    all_by_key: dict[tuple[int, str], dict[str, dict[str, float]]] = defaultdict(dict)
    by_repo_4k: dict[tuple[str, str], dict[str, dict[str, float]]] = defaultdict(dict)

    for r in rows:
        sp = r["split"]
        b = int(r["token_budget"])
        c = r["condition"]
        tid = r["task_id"]
        rep = r["repository_id"]
        vals = {
            "file_recall": float(r["file_recall"]),
            "file_f1": float(r["file_f1"]),
            "file_precision": float(r["file_precision"]),
            "symbol_recall": float(r["symbol_recall"]),
            "query_ms": float(r["query_ms"]),
        }
        by_key[(sp, b, c)][tid] = vals
        all_by_key[(b, c)][tid] = vals
        if b == 4000:
            by_repo_4k[(rep, c)][tid] = vals

    comparisons = [
        ("v28_vs_bm25", "A_bm25_baseline", "D_graphlox_v28"),
        ("v28_vs_v26", "B_graphlox_v26", "D_graphlox_v28"),
        ("v28_vs_v27", "C_graphlox_v27", "D_graphlox_v28"),
        ("v27_vs_bm25", "A_bm25_baseline", "C_graphlox_v27"),
    ]
    metrics = ("file_recall", "file_f1", "symbol_recall", "query_ms")

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "source_csv": str(csv_path),
        "n_total_tasks": 80,
        "overall_n80": defaultdict(lambda: defaultdict(dict)),
        "by_split": defaultdict(lambda: defaultdict(lambda: defaultdict(dict))),
        "by_repo_4k_v28_vs_bm25": {},
    }

    # Overall N=80
    p_family_overall: list[tuple[str, float]] = []
    for cname, ca, cb in comparisons:
        for b in BUDGETS:
            tids = sorted(all_by_key[(b, ca)].keys())
            for met in metrics:
                a_v = [all_by_key[(b, ca)][t][met] for t in tids]
                b_v = [all_by_key[(b, cb)][t][met] for t in tids]
                res = paired_test(a_v, b_v)
                report["overall_n80"][cname][str(b)][met] = res
                if met in ("file_recall", "file_f1", "symbol_recall"):
                    p_family_overall.append((f"{cname}|{b}|{met}", res["p_value_raw"]))

    adj_overall = holm_bonferroni(p_family_overall)
    for k, p_adj in adj_overall.items():
        cname, b_s, met = k.split("|")
        report["overall_n80"][cname][b_s][met]["p_value_holm"] = p_adj
        report["overall_n80"][cname][b_s][met]["significant_holm_005"] = p_adj < 0.05

    # Per split (Dev 20, Val 20, Held-Out 40)
    for sp in ("development", "validation", "final_heldout"):
        p_fam_sp: list[tuple[str, float]] = []
        for cname, ca, cb in comparisons:
            for b in BUDGETS:
                tids = sorted(by_key[(sp, b, ca)].keys())
                for met in metrics:
                    a_v = [by_key[(sp, b, ca)][t][met] for t in tids]
                    b_v = [by_key[(sp, b, cb)][t][met] for t in tids]
                    res = paired_test(a_v, b_v)
                    report["by_split"][sp][cname][str(b)][met] = res
                    if met in ("file_recall", "file_f1", "symbol_recall"):
                        p_fam_sp.append((f"{cname}|{b}|{met}", res["p_value_raw"]))
        adj_sp = holm_bonferroni(p_fam_sp)
        for k, p_adj in adj_sp.items():
            cname, b_s, met = k.split("|")
            report["by_split"][sp][cname][b_s][met]["p_value_holm"] = p_adj
            report["by_split"][sp][cname][b_s][met]["significant_holm_005"] = p_adj < 0.05

    # Per-repository breakdown @ 4K (v2.8 vs BM25)
    for rep in sorted({r["repository_id"] for r in rows}):
        tids = sorted(by_repo_4k[(rep, "A_bm25_baseline")].keys())
        report["by_repo_4k_v28_vs_bm25"][rep] = {
            "n_tasks": len(tids),
            "file_recall": paired_test(
                [by_repo_4k[(rep, "A_bm25_baseline")][t]["file_recall"] for t in tids],
                [by_repo_4k[(rep, "D_graphlox_v28")][t]["file_recall"] for t in tids],
            ),
            "file_f1": paired_test(
                [by_repo_4k[(rep, "A_bm25_baseline")][t]["file_f1"] for t in tids],
                [by_repo_4k[(rep, "D_graphlox_v28")][t]["file_f1"] for t in tids],
            ),
            "symbol_recall": paired_test(
                [by_repo_4k[(rep, "A_bm25_baseline")][t]["symbol_recall"] for t in tids],
                [by_repo_4k[(rep, "D_graphlox_v28")][t]["symbol_recall"] for t in tids],
            ),
        }

    out_path = CAMP_DIR / "statistics/statistical_analysis.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print("=== KEY PAIRED STATISTICAL TESTS (OVERALL N=80, HOLM-BONFERRONI CORRECTED) ===")
    for cname in ("v28_vs_bm25", "v28_vs_v26", "v28_vs_v27"):
        print(f"\n--- {cname} ---")
        for b in (1000, 2000, 4000, 8000):
            r = report["overall_n80"][cname][str(b)]["file_recall"]
            f = report["overall_n80"][cname][str(b)]["file_f1"]
            s = report["overall_n80"][cname][str(b)]["symbol_recall"]
            print(
                f"  @{b:4d} | Rec diff={r['mean_diff_b_minus_a']*100:+6.2f}pp CI={r['ci95_diff']} p_holm={r['p_value_holm']:.2e} (W/T/L={r['wins_b']}/{r['ties']}/{r['losses_b']}) "
                f"| F1 diff={f['mean_diff_b_minus_a']:+.4f} p_holm={f['p_value_holm']:.2e} "
                f"| Sym diff={s['mean_diff_b_minus_a']*100:+5.2f}pp p_holm={s['p_value_holm']:.2e}"
            )

    print("\n=== LOCKED FINAL HELD-OUT (N=40) — v2.8 vs BM25 ===")
    for b in (500, 1000, 2000, 4000, 8000):
        r = report["by_split"]["final_heldout"]["v28_vs_bm25"][str(b)]["file_recall"]
        f = report["by_split"]["final_heldout"]["v28_vs_bm25"][str(b)]["file_f1"]
        print(
            f"  @{b:4d} | Rec diff={r['mean_diff_b_minus_a']*100:+6.2f}pp CI={r['ci95_diff']} p_holm={r['p_value_holm']:.2e} dz={r['cohens_dz']:.2f} "
            f"| F1 diff={f['mean_diff_b_minus_a']:+.4f} p_holm={f['p_value_holm']:.2e}"
        )


if __name__ == "__main__":
    main()
