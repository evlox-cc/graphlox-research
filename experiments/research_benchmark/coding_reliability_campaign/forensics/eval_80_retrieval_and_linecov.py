"""Full 80-Task x 12-Repo Offline Retrieval + Exact Gold-Symbol Line-Coverage Comparison (Frozen v2.8 vs Frozen v28-CR)."""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_NEW = Path("experiments/research_benchmark/coding_reliability_campaign")
sys.path.insert(0, str((CAMP_NEW / "forensics").resolve()))

from analyze_30_runs import _extract_delivered_lines_by_file, _extract_symbol_spans
from graphlox.product.v28_coding_reliability import CodingReliabilityEngine


def main() -> None:
    tasks = json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())

    t0_all = time.perf_counter()
    summary = {"budgets": {}}

    for b in (2000, 4000):
        agg = defaultdict(lambda: {"n": 0, "v28_frec": 0.0, "cr_frec": 0.0, "v28_lcov": 0.0, "cr_lcov": 0.0, "v28_irr": 0.0, "cr_irr": 0.0})
        for task in tasks:
            tid = task["task_id"]
            sp = task["split"]
            gt = gt_all[tid]
            snap = Path(task["snapshot_path"])
            gold_files = gt["expected_files_evaluation_only"]
            gold_syms = gt["expected_symbols_evaluation_only"]

            r28 = json.loads((CAMP_OLD / "retrieval/raw" / tid / f"D_graphlox_v28_b{b}.json").read_text())["retrieval"]
            eng_cr = CodingReliabilityEngine(
                snap, state_dir=CAMP_OLD / "retrieval/indexes" / tid, reuse_shared_lexical_if_present=True
            )
            rcr = eng_cr.context(task["task_description"], token_budget=b)

            # Precompute AST gold symbol spans once per task
            ast_spans = {gf: _extract_symbol_spans(snap / gf, gold_syms) for gf in gold_files}

            def _score(sel_files: list[str], rendered: str) -> tuple[float, float, float]:
                frec = len(set(sel_files) & set(gold_files)) / max(1, len(gold_files))
                dl = _extract_delivered_lines_by_file(rendered, "glox")
                tot_l = cov_l = 0
                for gf, spans in ast_spans.items():
                    for _, (s, e, _) in spans.items():
                        rng = set(range(s, e + 1))
                        tot_l += len(rng)
                        cov_l += len(rng & dl.get(gf, set()))
                lcov = cov_l / tot_l if tot_l else 0.0
                blks = rendered.split("\n---\n")
                g_ch = sum(len(x) for x in blks if x.splitlines() and any(gf in x.splitlines()[0] for gf in gold_files))
                i_ch = sum(len(x) for x in blks) - g_ch
                irr = i_ch / max(1, g_ch + i_ch)
                return frec, lcov, irr

            f28, l28, i28 = _score(r28["selected_files"], r28["rendered_context"])
            fcr, lcr, icr = _score(rcr["selected_files"], rcr["rendered_context"])

            for grp in ("overall_80", sp):
                d = agg[grp]
                d["n"] += 1
                d["v28_frec"] += f28; d["cr_frec"] += fcr
                d["v28_lcov"] += l28; d["cr_lcov"] += lcr
                d["v28_irr"] += i28; d["cr_irr"] += icr

        summary["budgets"][str(b)] = {
            grp: {
                "n": d["n"],
                "v28_file_recall": round(d["v28_frec"] / d["n"], 4),
                "cr_file_recall": round(d["cr_frec"] / d["n"], 4),
                "v28_gold_line_cov": round(d["v28_lcov"] / d["n"], 4),
                "cr_gold_line_cov": round(d["cr_lcov"] / d["n"], 4),
                "v28_irrel_ratio": round(d["v28_irr"] / d["n"], 4),
                "cr_irrel_ratio": round(d["cr_irr"] / d["n"], 4),
            }
            for grp, d in sorted(agg.items())
        }
        ov = summary["budgets"][str(b)]["overall_80"]
        print(
            f"Budget {b} (N=80) | FileRec: v28={ov['v28_file_recall']*100:.1f}% -> CR={ov['cr_file_recall']*100:.1f}% | "
            f"GoldSymLineCov: v28={ov['v28_gold_line_cov']*100:.1f}% -> CR={ov['cr_gold_line_cov']*100:.1f}% | "
            f"Irrel: v28={ov['v28_irrel_ratio']*100:.1f}% -> CR={ov['cr_irrel_ratio']*100:.1f}%",
            flush=True,
        )

    summary["elapsed_s"] = round(time.perf_counter() - t0_all, 2)
    (CAMP_NEW / "forensics/all80_retrieval_and_linecov.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
