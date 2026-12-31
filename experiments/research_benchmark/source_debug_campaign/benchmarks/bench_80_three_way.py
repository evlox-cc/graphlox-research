"""3-Way 80-Task x 12-Repo Context Quality Benchmark: Frozen v2.8 vs Frozen v28-CR vs New v29-debug."""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_CR = Path("experiments/research_benchmark/coding_reliability_campaign")
CAMP_SD = Path("experiments/research_benchmark/source_debug_campaign")
sys.path.insert(0, str((CAMP_CR / "forensics").resolve()))

from analyze_30_runs import _extract_delivered_lines_by_file, _extract_symbol_spans
from graphlox.product.v29_debug import V29DebugEngine


def main() -> None:
    tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())
    cr_prev = json.loads((CAMP_CR / "forensics/all80_retrieval_and_linecov.json").read_text())

    t0 = time.perf_counter()
    out: dict = {"budgets": {}}

    for b in (2000, 4000):
        agg = defaultdict(lambda: {"n": 0, "frec": 0.0, "ff1": 0.0, "lcov": 0.0, "irr": 0.0, "qms": 0.0})
        for task in tasks:
            tid = task["task_id"]
            sp = task["split"]
            gt = gt_all[tid]
            snap = Path(task["snapshot_path"])
            gold_files = gt["expected_files_evaluation_only"]
            gold_syms = gt["expected_symbols_evaluation_only"]

            eng = V29DebugEngine(
                snap, state_dir=CAMP_OLD / "retrieval/indexes" / tid, reuse_shared_lexical_if_present=True
            )
            # Warm file_hashes once so query_ms reflects warm query latency cleanly
            eng._get_file_hashes_cached()
            tq = time.perf_counter()
            res = eng.context(task["task_description"], token_budget=b)
            q_ms = (time.perf_counter() - tq) * 1000.0

            sel = set(res["selected_files"])
            gset = set(gold_files)
            tp = len(sel & gset)
            frec = tp / max(1, len(gset))
            fprec = tp / max(1, len(sel))
            ff1 = (2 * fprec * frec / (fprec + frec)) if (fprec + frec) else 0.0

            dl = _extract_delivered_lines_by_file(res["rendered_context"], "glox")
            tot_l = cov_l = 0
            for gf in gold_files:
                for _, (s, e, _) in _extract_symbol_spans(snap / gf, gold_syms).items():
                    rng = set(range(s, e + 1))
                    tot_l += len(rng)
                    cov_l += len(rng & dl.get(gf, set()))
            lcov = cov_l / tot_l if tot_l else 0.0

            blks = res["rendered_context"].split("\n---\n")
            g_ch = sum(len(x) for x in blks if x.splitlines() and any(gf in x.splitlines()[0] for gf in gold_files))
            i_ch = sum(len(x) for x in blks) - g_ch
            irr = i_ch / max(1, g_ch + i_ch)

            for grp in ("overall_80", sp):
                d = agg[grp]
                d["n"] += 1
                d["frec"] += frec; d["ff1"] += ff1; d["lcov"] += lcov; d["irr"] += irr; d["qms"] += q_ms

        out["budgets"][str(b)] = {}
        for grp in ("overall_80", "development", "validation", "final_heldout"):
            d = agg[grp]
            p = cr_prev["budgets"][str(b)][grp]
            out["budgets"][str(b)][grp] = {
                "n": d["n"],
                "v28_file_recall": p["v28_file_recall"],
                "cr_file_recall": p["cr_file_recall"],
                "v29_file_recall": round(d["frec"] / d["n"], 4),
                "v29_file_f1": round(d["ff1"] / d["n"], 4),
                "v28_gold_line_cov": p["v28_gold_line_cov"],
                "cr_gold_line_cov": p["cr_gold_line_cov"],
                "v29_gold_line_cov": round(d["lcov"] / d["n"], 4),
                "v28_irrel_ratio": p["v28_irrel_ratio"],
                "cr_irrel_ratio": p["cr_irrel_ratio"],
                "v29_irrel_ratio": round(d["irr"] / d["n"], 4),
                "v29_warm_query_ms": round(d["qms"] / d["n"], 1),
            }
        ov = out["budgets"][str(b)]["overall_80"]
        print(
            f"Budget {b} (N=80) | FileRec: v28={ov['v28_file_recall']*100:.1f}% CR={ov['cr_file_recall']*100:.1f}% -> v29={ov['v29_file_recall']*100:.1f}% | "
            f"LineCov: v28={ov['v28_gold_line_cov']*100:.1f}% CR={ov['cr_gold_line_cov']*100:.1f}% -> v29={ov['v29_gold_line_cov']*100:.1f}% | "
            f"Irrel: v28={ov['v28_irrel_ratio']*100:.1f}% CR={ov['cr_irrel_ratio']*100:.1f}% -> v29={ov['v29_irrel_ratio']*100:.1f}% | Q={ov['v29_warm_query_ms']}ms",
            flush=True,
        )

    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    (CAMP_SD / "benchmarks/bench_80_three_way.json").write_text(
        json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
