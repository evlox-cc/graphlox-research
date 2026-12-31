"""Full 80-Task x 12-Repository Retrieval-Only Benchmark (BM25 vs v2.6 vs v2.7 x 5 Budgets = 1,200 Runs).

Saves per-task raw JSON records, unified 1,200-run CSV, and aggregate JSON broken down by:
- Overall (all 80 tasks)
- Split (`development` 20, `validation` 20, `final_heldout` 40)
- Repository (all 12 repositories)
- Budget (`500`, `1000`, `2000`, `4000`, `8000`)

Also supports `--system v28_candidate` later so the isolated v2.8 candidate can be evaluated
on Dev, Validation, and (once frozen) Final Held-Out splits using the exact same harness.
"""

from __future__ import annotations

import argparse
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
sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))

from bm25_baseline import ConventionalBM25Retriever
from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.storage import RepoGraphStore
from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridRepoIntelligenceEngine

BUDGETS = (500, 1000, 2000, 4000, 8000)


def _norm_sym(sym: str) -> str:
    return sym.split(".")[-1].split("::")[-1].strip().lower()


def evaluate_retrieval(res: dict[str, Any], gt: dict[str, Any]) -> dict[str, Any]:
    gold_files = set(gt["expected_files_evaluation_only"])
    ret_files = set(res["selected_files"])
    tp_files = sorted(gold_files & ret_files)
    missed = sorted(gold_files - ret_files)
    irrel = sorted(ret_files - gold_files)

    f_prec = len(tp_files) / len(ret_files) if ret_files else 0.0
    f_rec = len(tp_files) / len(gold_files) if gold_files else 0.0
    f_f1 = (2 * f_prec * f_rec / (f_prec + f_rec)) if (f_prec + f_rec) > 0 else 0.0

    gold_syms = list(gt.get("expected_symbols_evaluation_only") or [])
    ret_txt_low = (res.get("rendered_context") or "").lower()
    ret_sym_names = {_norm_sym(str(s.get("qualified_name", ""))) for s in res.get("selected_snippets", [])}
    hit_syms = []
    for gs in gold_syms:
        short = _norm_sym(gs)
        if short and (short in ret_sym_names or f"def {short}(" in ret_txt_low or f"class {short}" in ret_txt_low):
            hit_syms.append(gs)
    sym_rec = len(hit_syms) / len(gold_syms) if gold_syms else 0.0
    sym_prec = len(hit_syms) / max(1, len(ret_sym_names)) if ret_sym_names else 0.0
    sym_f1 = (2 * sym_prec * sym_rec / (sym_prec + sym_rec)) if (sym_prec + sym_rec) > 0 else 0.0

    return {
        "gold_file_count": len(gold_files),
        "retrieved_file_count": len(ret_files),
        "relevant_files_hit": len(tp_files),
        "gold_file_any_hit": 1 if tp_files else 0,
        "irrelevant_files_count": len(irrel),
        "file_precision": round(f_prec, 4),
        "file_recall": round(f_rec, 4),
        "file_f1": round(f_f1, 4),
        "gold_symbol_count": len(gold_syms),
        "symbol_hits": len(hit_syms),
        "gold_symbol_any_hit": 1 if hit_syms else 0,
        "symbol_precision": round(sym_prec, 4),
        "symbol_recall": round(sym_rec, 4),
        "symbol_f1": round(sym_f1, 4),
        "budget_compliant": res["tokens_used"] <= res["token_budget"],
        "relevant_files_retrieved": tp_files,
        "relevant_files_missed": missed,
    }


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {}
    n = len(rows)
    return {
        "n_tasks": n,
        "mean_tokens_used": round(sum(r["tokens_used"] for r in rows) / n, 1),
        "budget_compliance_rate": round(sum(1 for r in rows if r["budget_compliant"]) / n, 4),
        "mean_file_precision": round(sum(r["file_precision"] for r in rows) / n, 4),
        "mean_file_recall": round(sum(r["file_recall"] for r in rows) / n, 4),
        "mean_file_f1": round(sum(r["file_f1"] for r in rows) / n, 4),
        "gold_file_hit_rate": round(sum(r["gold_file_any_hit"] for r in rows) / n, 4),
        "mean_symbol_precision": round(sum(r["symbol_precision"] for r in rows) / n, 4),
        "mean_symbol_recall": round(sum(r["symbol_recall"] for r in rows) / n, 4),
        "mean_symbol_f1": round(sum(r["symbol_f1"] for r in rows) / n, 4),
        "gold_symbol_hit_rate": round(sum(r["gold_symbol_any_hit"] for r in rows) / n, 4),
        "mean_irrelevant_files": round(sum(r["irrelevant_files_count"] for r in rows) / n, 2),
        "mean_index_ms": round(sum(r["index_ms"] for r in rows) / n, 1),
        "mean_query_ms": round(sum(r["query_ms"] for r in rows) / n, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", default="development,validation,final_heldout")
    parser.add_argument("--systems", default="A_bm25_baseline,B_graphlox_v26,C_graphlox_v27")
    parser.add_argument("--tag", default="baseline_80")
    args = parser.parse_args()

    wanted_splits = set(args.splits.split(","))
    wanted_systems = args.systems.split(",")

    tasks = [
        t for t in json.loads((CAMP_DIR / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
        if t["split"] in wanted_splits
    ]
    gt_all = json.loads((CAMP_DIR / "manifests/ground_truth_80_eval_only.json").read_text(encoding="utf-8"))

    idx_root = CAMP_DIR / "retrieval/indexes"
    raw_root = CAMP_DIR / "retrieval/raw"
    idx_root.mkdir(parents=True, exist_ok=True)
    raw_root.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()

    for i, task in enumerate(tasks, start=1):
        tid = task["task_id"]
        rep = task["repository_id"]
        sp = task["split"]
        snap = Path(task["snapshot_path"])
        desc = task["task_description"]
        gt = gt_all[tid]
        task_raw = raw_root / tid
        task_raw.mkdir(parents=True, exist_ok=True)
        idx_dir = idx_root / tid

        # Build shared SQLite graph + lexical index if any GraphLox arm is requested
        need_glox = any(s in wanted_systems for s in ("B_graphlox_v26", "C_graphlox_v27", "D_graphlox_v28"))
        glox_idx_ms = 0.0
        if need_glox:
            eng27 = HybridRepoIntelligenceEngine(snap, state_dir=idx_dir)
            t0 = time.perf_counter()
            if not (idx_dir / "repo_graph.sqlite").is_file() or not (idx_dir / "hybrid_lexical.sqlite").is_file():
                sres = eng27.index(force_full=True)
                assert sres.integrity_errors == (), f"Integrity errors on {tid}: {sres.integrity_errors[:3]}"
            glox_idx_ms = (time.perf_counter() - t0) * 1000.0
            del eng27

        # Condition A: BM25
        bm25 = None
        if "A_bm25_baseline" in wanted_systems:
            if not all((task_raw / f"A_bm25_baseline_b{b}.json").is_file() for b in BUDGETS):
                bm25 = ConventionalBM25Retriever(snap)
                bm25.build_index()

        # Condition B: v2.6 (reuses repo_graph.sqlite cleanly)
        eng26 = None
        if "B_graphlox_v26" in wanted_systems:
            if not all((task_raw / f"B_graphlox_v26_b{b}.json").is_file() for b in BUDGETS):
                eng26 = RepoIntelligenceEngine(snap)
                st26 = RepoGraphStore(snap, backend="sqlite")
                st26._state_dir = idx_dir
                st26._sqlite_path = idx_dir / "repo_graph.sqlite"
                st26._json_path = idx_dir / "repo_graph.json"
                st26._lock_path = idx_dir / "sync.lock"
                eng26._sync_engine._store = st26

        # Condition C: v2.7 (lazy SQLite path)
        eng27_lazy = None
        if "C_graphlox_v27" in wanted_systems:
            if not all((task_raw / f"C_graphlox_v27_b{b}.json").is_file() for b in BUDGETS):
                eng27_lazy = HybridRepoIntelligenceEngine(snap, state_dir=idx_dir)

        # Condition D: v2.8 candidate (if requested; reuses shared SQLite graph/lexical index cleanly)
        eng28_lazy = None
        if "D_graphlox_v28" in wanted_systems:
            from graphlox.product.v28_candidate import CandidateV28Engine
            if not all((task_raw / f"D_graphlox_v28_b{b}.json").is_file() for b in BUDGETS):
                eng28_lazy = CandidateV28Engine(snap, state_dir=idx_dir)
            glox28_idx_ms = glox_idx_ms
        else:
            glox28_idx_ms = 0.0

        for b in BUDGETS:
            for sys_name in wanted_systems:
                rf = task_raw / f"{sys_name}_b{b}.json"
                if rf.is_file():
                    rec = json.loads(rf.read_text(encoding="utf-8"))
                    ret = rec["retrieval"]
                    ev = rec["evaluation"]
                else:
                    t_q0 = time.perf_counter()
                    if sys_name == "A_bm25_baseline":
                        assert bm25 is not None
                        ret = bm25.retrieve(desc, token_budget=b)
                    elif sys_name == "B_graphlox_v26":
                        assert eng26 is not None
                        c = eng26.context(desc, token_budget=b)
                        ret = {
                            "condition": sys_name, "version": REPO_INTEL_VERSION,
                            "token_budget": b, "tokens_used": c["tokens_used"],
                            "index_ms": round(glox_idx_ms, 2), "query_ms": round((time.perf_counter() - t_q0) * 1000, 2),
                            "selected_files": c["selected_files"], "selected_snippets": c["selected_snippets"],
                            "rendered_context": c["rendered_context"],
                        }
                    elif sys_name == "C_graphlox_v27":
                        assert eng27_lazy is not None
                        c = eng27_lazy.context(desc, token_budget=b)
                        ret = {
                            "condition": sys_name, "version": HYBRID_ENGINE_VERSION,
                            "token_budget": b, "tokens_used": c["tokens_used"],
                            "index_ms": round(glox_idx_ms, 2), "query_ms": round((time.perf_counter() - t_q0) * 1000, 2),
                            "selected_files": c["selected_files"], "selected_snippets": c["selected_snippets"],
                            "diagnostics": c["diagnostics"], "rendered_context": c["rendered_context"],
                        }
                    elif sys_name == "D_graphlox_v28":
                        assert eng28_lazy is not None
                        c = eng28_lazy.context(desc, token_budget=b)
                        ret = {
                            "condition": sys_name, "version": c["version"],
                            "token_budget": b, "tokens_used": c["tokens_used"],
                            "index_ms": round(glox28_idx_ms, 2), "query_ms": round((time.perf_counter() - t_q0) * 1000, 2),
                            "selected_files": c["selected_files"], "selected_snippets": c["selected_snippets"],
                            "diagnostics": c["diagnostics"], "rendered_context": c["rendered_context"],
                        }
                    else:
                        raise ValueError(sys_name)

                    ev = evaluate_retrieval(ret, gt)
                    rf.write_text(
                        json.dumps({
                            "run_id": f"{tid}__{sys_name}__b{b}",
                            "timestamp_utc": datetime.now(UTC).isoformat(),
                            "task_id": tid, "repository_id": rep, "split": sp,
                            "condition": sys_name, "token_budget": b,
                            "retrieval": ret, "evaluation": ev,
                        }, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8",
                    )

                rows.append({
                    "task_id": tid, "repository_id": rep, "split": sp,
                    "condition": sys_name, "token_budget": b,
                    "tokens_used": ret["tokens_used"], "budget_compliant": ev["budget_compliant"],
                    "index_ms": ret["index_ms"], "query_ms": ret["query_ms"],
                    "gold_file_count": ev["gold_file_count"], "retrieved_file_count": ev["retrieved_file_count"],
                    "relevant_files_hit": ev["relevant_files_hit"], "gold_file_any_hit": ev["gold_file_any_hit"],
                    "irrelevant_files_count": ev["irrelevant_files_count"],
                    "file_precision": ev["file_precision"], "file_recall": ev["file_recall"], "file_f1": ev["file_f1"],
                    "gold_symbol_count": ev["gold_symbol_count"], "symbol_hits": ev["symbol_hits"],
                    "gold_symbol_any_hit": ev["gold_symbol_any_hit"],
                    "symbol_precision": ev["symbol_precision"], "symbol_recall": ev["symbol_recall"], "symbol_f1": ev["symbol_f1"],
                })

        del bm25, eng26, eng27_lazy, eng28_lazy
        gc.collect()
        if i % 10 == 0 or i == len(tasks):
            print(f"  Progress: {i}/{len(tasks)} tasks complete ({time.perf_counter() - t_all:.1f}s)", flush=True)

    csv_path = CAMP_DIR / f"retrieval/retrieval_{args.tag}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary: dict[str, Any] = {
        "tag": args.tag,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "total_runs": len(rows),
        "elapsed_s": round(time.perf_counter() - t_all, 2),
        "overall": defaultdict(dict),
        "by_split": defaultdict(lambda: defaultdict(dict)),
        "by_repo_4k": defaultdict(dict),
    }
    for sys_name in wanted_systems:
        for b in BUDGETS:
            sub = [r for r in rows if r["condition"] == sys_name and r["token_budget"] == b]
            summary["overall"][sys_name][str(b)] = _aggregate(sub)
            for sp in sorted(wanted_splits):
                sub_sp = [r for r in sub if r["split"] == sp]
                if sub_sp:
                    summary["by_split"][sp][sys_name][str(b)] = _aggregate(sub_sp)
        for rep in sorted({r["repository_id"] for r in rows}):
            sub_r = [r for r in rows if r["condition"] == sys_name and r["token_budget"] == 4000 and r["repository_id"] == rep]
            if sub_r:
                summary["by_repo_4k"][rep][sys_name] = _aggregate(sub_r)

    (CAMP_DIR / f"retrieval/retrieval_{args.tag}_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"\n=== RETRIEVAL {args.tag} COMPLETE: {len(rows)} runs in {summary['elapsed_s']}s ===")
    for b in BUDGETS:
        line = f"Budget {b:4d} |"
        for s in wanted_systems:
            m = summary["overall"][s][str(b)]
            line += f" {s[:6]}: Rec={m['mean_file_recall']*100:5.1f}% F1={m['mean_file_f1']:.3f} Sym={m['mean_symbol_recall']*100:4.1f}% Q={m['mean_query_ms']:5.0f}ms |"
        print(line)


if __name__ == "__main__":
    main()
