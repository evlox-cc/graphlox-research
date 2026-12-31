"""Compare exact Gold-Symbol Source-Line Coverage: Frozen v2.8 vs `v28-coding-reliability-candidate-01` on Dev 10."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_NEW = Path("experiments/research_benchmark/coding_reliability_campaign")
sys.path.insert(0, str((CAMP_NEW / "forensics").resolve()))

from analyze_30_runs import _extract_delivered_lines_by_file, _extract_symbol_spans
from graphlox.product.v28_coding_reliability import CodingReliabilityEngine


def main() -> None:
    tasks = [
        t for t in json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())
        if t["split"] == "development" and t["in_model_eval"]
    ]
    tasks.sort(key=lambda x: x["task_id"])
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())

    out = {"by_budget": {}}
    for b in (2000, 4000):
        v28_frec = v28_lcov = v28_irr = 0.0
        cr_frec = cr_lcov = cr_irr = 0.0
        rows = []
        for task in tasks:
            tid = task["task_id"]
            gt = gt_all[tid]
            snap = Path(task["snapshot_path"])
            gold_files = gt["expected_files_evaluation_only"]
            gold_syms = gt["expected_symbols_evaluation_only"]

            # Frozen v2.8 delivered context
            r28 = json.loads((CAMP_OLD / "retrieval/raw" / tid / f"D_graphlox_v28_b{b}.json").read_text())["retrieval"]
            # Coding-reliability candidate (reusing shared read-only lexical index cleanly!)
            eng_cr = CodingReliabilityEngine(
                snap,
                state_dir=CAMP_OLD / "retrieval/indexes" / tid,
                reuse_shared_lexical_if_present=True,
            )
            t0 = time.perf_counter()
            rcr = eng_cr.context(task["task_description"], token_budget=b)
            q_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            def _score_ctx(sel_files: list[str], rendered: str) -> tuple[float, float, float]:
                frec = len(set(sel_files) & set(gold_files)) / len(gold_files)
                dl = _extract_delivered_lines_by_file(rendered, "glox")
                tot_l = cov_l = 0
                for gf in gold_files:
                    for _, (s, e, _) in _extract_symbol_spans(snap / gf, gold_syms).items():
                        sp = set(range(s, e + 1))
                        tot_l += len(sp)
                        cov_l += len(sp & dl.get(gf, set()))
                lcov = cov_l / tot_l if tot_l else 0.0
                blks = rendered.split("\n---\n")
                g_ch = sum(len(x) for x in blks if x.splitlines() and any(gf in x.splitlines()[0] for gf in gold_files))
                i_ch = sum(len(x) for x in blks) - g_ch
                irr = i_ch / max(1, g_ch + i_ch)
                return frec, lcov, irr

            f28, l28, i28 = _score_ctx(r28["selected_files"], r28["rendered_context"])
            fcr, lcr, icr = _score_ctx(rcr["selected_files"], rcr["rendered_context"])
            v28_frec += f28; v28_lcov += l28; v28_irr += i28
            cr_frec += fcr; cr_lcov += lcr; cr_irr += icr
            rows.append({
                "task_id": tid,
                "v28_file_recall": round(f28, 4), "cr_file_recall": round(fcr, 4),
                "v28_gold_line_cov": round(l28, 4), "cr_gold_line_cov": round(lcr, 4),
                "v28_irrel_ratio": round(i28, 4), "cr_irrel_ratio": round(icr, 4),
                "cr_tokens": rcr["tokens_used"], "cr_query_ms": q_ms,
            })

        n = len(tasks)
        out["by_budget"][str(b)] = {
            "v28_mean_file_recall": round(v28_frec / n, 4),
            "cr_mean_file_recall": round(cr_frec / n, 4),
            "v28_mean_gold_line_cov": round(v28_lcov / n, 4),
            "cr_mean_gold_line_cov": round(cr_lcov / n, 4),
            "v28_mean_irrel_ratio": round(v28_irr / n, 4),
            "cr_mean_irrel_ratio": round(cr_irr / n, 4),
            "tasks": rows,
        }
        print(
            f"Budget {b} | FileRec: v28={v28_frec/n*100:.1f}% -> CR={cr_frec/n*100:.1f}% | "
            f"GoldSymLineCov: v28={v28_lcov/n*100:.1f}% -> CR={cr_lcov/n*100:.1f}% | "
            f"Irrel: v28={v28_irr/n*100:.1f}% -> CR={cr_irr/n*100:.1f}%"
        )
        for r in rows:
            print(
                f"  {r['task_id']:32s} | FRec {r['v28_file_recall']:.2f}->{r['cr_file_recall']:.2f} "
                f"| LineCov {r['v28_gold_line_cov']:.2f}->{r['cr_gold_line_cov']:.2f} "
                f"| Irrel {r['v28_irrel_ratio']:.2f}->{r['cr_irrel_ratio']:.2f}"
            )

    (CAMP_NEW / "forensics/dev10_context_coverage_comparison.json").write_text(
        json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
