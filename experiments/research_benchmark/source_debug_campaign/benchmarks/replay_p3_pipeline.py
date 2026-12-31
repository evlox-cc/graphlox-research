"""Replay ALL 20 Historical P3 Model Responses (Dev 10 + Val 5 + Held-Out 5) through v29_debug Patch Pipeline (`SD-02`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_CR = Path("experiments/research_benchmark/coding_reliability_campaign")
CAMP_SD = Path("experiments/research_benchmark/source_debug_campaign")
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))

from graphlox.product.v29_debug import (
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
    validate_unified_diff_v29,
)
from ollama_eval_runner import apply_patch_in_isolated_worktree


def main() -> None:
    tasks = {t["task_id"]: t for t in json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())}
    rows = []
    cr_ok = v29_ok = v29_applied = rep_detected = partial_rolled = 0

    for sub in ("development/dev10_cr_both", "validation/val5_gate", "final_heldout/heldout5_final"):
        split = sub.split("/")[0]
        for rf in sorted((CAMP_CR / sub).glob("*P3_verbatim_search_replace__rep0.json")):
            r = json.loads(rf.read_text())
            tid = r["task_id"]
            snap = Path(tasks[tid]["snapshot_path"])
            raw = r["generation_orig"].get("raw_response", "")
            prev_app = bool(r["final"]["applied"])
            if prev_app:
                cr_ok += 1

            flagged, flag_reason = detect_repetition_or_truncation(raw)
            if flagged:
                rep_detected += 1
            edits = extract_search_replace_blocks_v29(raw)
            comp = compile_search_replace_to_diff_v29(snap, edits)
            if comp.partial_failure_rolled_back:
                partial_rolled += 1
            app_ok = False
            if comp.ok and comp.unified_diff:
                v29_ok += 1
                if validate_unified_diff_v29(comp.unified_diff).valid:
                    app_ok = bool(apply_patch_in_isolated_worktree(snap, comp.unified_diff).get("applied"))
                    if app_ok:
                        v29_applied += 1

            rows.append({
                "split": split, "task_id": tid,
                "v28_cr_applied": prev_app,
                "v29_edits_extracted": len(edits),
                "v29_compiled": comp.ok,
                "v29_applied": app_ok,
                "v29_repetition_or_truncation": flag_reason,
                "v29_partial_rolled_back": comp.partial_failure_rolled_back,
                "v29_errors": list(comp.errors),
            })
            if app_ok != prev_app or flagged or comp.partial_failure_rolled_back:
                print(
                    f"  [{split:13s}] {tid:32s} | cr_app={int(prev_app)} -> v29_app={int(app_ok)} "
                    f"| flag={flag_reason} | partial_rb={comp.partial_failure_rolled_back}",
                    flush=True,
                )

    summary = {
        "total_p3_responses": len(rows),
        "v28_cr_applied": cr_ok,
        "v29_compiled": v29_ok,
        "v29_applied": v29_applied,
        "repetition_or_truncation_detected": rep_detected,
        "partial_failures_rolled_back": partial_rolled,
        "rows": rows,
    }
    (CAMP_SD / "benchmarks/p3_pipeline_replay_20.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"\n=== P3 REPLAY COMPLETE (N={len(rows)}) | v28-CR applied={cr_ok} -> v29 applied={v29_applied} "
        f"| rep/trunc flagged={rep_detected} | partial rollbacks={partial_rolled} ==="
    )


if __name__ == "__main__":
    main()
