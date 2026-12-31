"""Reproducible offline ablation runner for ADCO v1.3 on the frozen Django benchmark dataset.

Executes zero live LLM calls. Runs:
  1. RQ-A Edge Rendering Ablation (Variants A, B, C, D)
  2. RQ-B Test-File Selection Ablation (Strategies A, B, C, D)
  3. RQ-C Early Stopping Ablation (Strategies A, B, C, D)
  4. Full V0–V7 Independent & Combined Ablation Matrix

Saves all configs, raw per-run metrics, aggregated CSV/JSON tables, and SHA-256 checksums
under ``experiments/adco_v13/``.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import resource
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from graphlox.adco_v121 import ADCOv121Config, AlgorithmVersion
from graphlox.adco_v121.accel import clear_graph_index_cache
from graphlox.adco_v121.intelligence import generate_candidates_v121
from graphlox.adco_v13.config import (
    ADCOv13Config,
    EdgeRenderingStrategy,
    StoppingStrategy,
    TestSelectionStrategy,
    make_ablation_presets,
)
from graphlox.adco_v13.engine import ADCOv13Engine
from graphlox.api import GraphLoxConfig, GraphLoxWorkspace
from graphlox.intelligence.expansion import TaskKind

CAT_TO_KIND: dict[str, TaskKind] = {
    "understanding": TaskKind.EXPLAIN,
    "bug_investigation": TaskKind.BUG_FIX,
    "feature_implementation": TaskKind.FEATURE,
}


def _symbol_matches(expected_sym: str, retrieved_syms: tuple[str, ...], context_text: str) -> bool:
    exp_low = expected_sym.lower()
    short = expected_sym.split(".")[-1].lower()
    for rs in retrieved_syms:
        rs_low = rs.lower()
        if exp_low in rs_low or rs_low.endswith(f"::{short}") or rs_low.endswith(f".{short}"):
            return True
    if re.search(rf"\b(class|def|async\s+def)\s+{re.escape(expected_sym.split('.')[-1])}\b", context_text):
        return True
    return False


def _eval_retrieval(
    expected_files: list[str],
    expected_symbols: list[str],
    selected_files: tuple[str, ...],
    selected_symbols: tuple[str, ...],
    rendered_text: str,
) -> dict[str, float]:
    exp_f = set(expected_files)
    ret_f = set(selected_files)
    hit_f = exp_f & ret_f
    f_rec = len(hit_f) / len(exp_f) if exp_f else 0.0
    f_pre = len(hit_f) / len(ret_f) if ret_f else 0.0
    f_f1 = (2 * f_pre * f_rec / (f_pre + f_rec)) if (f_pre + f_rec) > 0 else 0.0

    hit_s = [s for s in expected_symbols if _symbol_matches(s, selected_symbols, rendered_text)]
    s_rec = len(hit_s) / len(expected_symbols) if expected_symbols else 0.0
    exp_short = {s.split(".")[-1].lower() for s in expected_symbols}
    matched_ret_s = [rs for rs in selected_symbols if any(es in rs.lower() for es in exp_short)]
    s_pre = len(matched_ret_s) / len(selected_symbols) if selected_symbols else 0.0
    s_f1 = (2 * s_pre * s_rec / (s_pre + s_rec)) if (s_pre + s_rec) > 0 else 0.0
    return {
        "file_recall": round(f_rec, 4),
        "file_precision": round(f_pre, 4),
        "file_f1": round(f_f1, 4),
        "symbol_recall": round(s_rec, 4),
        "symbol_precision": round(s_pre, 4),
        "symbol_f1": round(s_f1, 4),
    }


def _paired_ci95(values: list[float]) -> tuple[float, float]:
    n = len(values)
    if n < 2:
        m = values[0] if n == 1 else 0.0
        return round(m, 2), round(m, 2)
    m = statistics.mean(values)
    se = statistics.stdev(values) / math.sqrt(n)
    tcrit = 2.045 if n >= 29 else 2.145
    return round(m - tcrit * se, 2), round(m + tcrit * se, 2)


def run_offline_django_studies(
    *,
    django_root: Path,
    tasks_path: Path,
    labels_path: Path,
    out_root: Path,
) -> dict[str, Any]:
    for sub in ("configs", "raw", "metrics", "reports", "logs", "checksums"):
        (out_root / sub).mkdir(parents=True, exist_ok=True)

    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))["tasks"]
    labels = json.loads(labels_path.read_text(encoding="utf-8"))["labels"]

    t_load0 = time.perf_counter()
    ws = GraphLoxWorkspace(
        django_root,
        config=GraphLoxConfig(algorithm_version=AlgorithmVersion.ADCO_V1_2_1),
    )
    graph = ws.load_graph()
    t_load = time.perf_counter() - t_load0

    clear_graph_index_cache()
    base_cfg = ADCOv121Config()

    # Precompute frozen ADCO v1.2.1 intelligence once per task (measuring cold + warm separately)
    intel_by_task: dict[str, Any] = {}
    intel_times: dict[str, float] = {}
    cold_start_s = 0.0
    for idx_i, t in enumerate(tasks):
        tid = t["task_id"]
        tkind = CAT_TO_KIND[t["category"]]
        t0 = time.perf_counter()
        intel = generate_candidates_v121(
            graph, t["prompt"], task_kind=tkind, config=base_cfg, use_fast_engine=True
        )
        dt = time.perf_counter() - t0
        if idx_i == 0:
            cold_start_s = dt
            # Measure warm query time on task_001 too
            t1 = time.perf_counter()
            intel = generate_candidates_v121(
                graph, t["prompt"], task_kind=tkind, config=base_cfg, use_fast_engine=True
            )
            dt = time.perf_counter() - t1
        intel_by_task[tid] = intel
        intel_times[tid] = dt

    # Build all unique configs across Studies 1–4
    presets = make_ablation_presets()
    all_configs: dict[str, ADCOv13Config] = {
        # RQ-A individual edge variants
        "EDGE_A_VERBOSE": presets["V0"],
        "EDGE_B_QNAME": ADCOv13Config(variant_id="EDGE_B_QNAME", edge_strategy=EdgeRenderingStrategy.COMPACT_QNAME),
        "EDGE_C_GROUPED": presets["V1"],
        "EDGE_D_TOPK": ADCOv13Config(variant_id="EDGE_D_TOPK", edge_strategy=EdgeRenderingStrategy.TOP_K_COMPACT),
        # RQ-B individual test-selection variants
        "TEST_A_DEFAULT": presets["V0"],
        "TEST_B_INTENT": presets["V2"],
        "TEST_C_RELEVANCE": ADCOv13Config(variant_id="TEST_C_RELEVANCE", test_strategy=TestSelectionStrategy.RELEVANCE_GATED),
        "TEST_D_CONDITIONAL": ADCOv13Config(variant_id="TEST_D_CONDITIONAL", test_strategy=TestSelectionStrategy.CONDITIONAL_UTILITY),
        # RQ-C individual stopping variants
        "STOP_A_FILL": presets["V0"],
        "STOP_B_MARGINAL": ADCOv13Config(variant_id="STOP_B_MARGINAL", stopping_strategy=StoppingStrategy.MARGINAL_GAIN_FLOOR),
        "STOP_C_COVERAGE": ADCOv13Config(variant_id="STOP_C_COVERAGE", stopping_strategy=StoppingStrategy.COVERAGE_AWARE),
        "STOP_D_COMBINED": presets["V3"],
        # Full V0–V7 ablation matrix
        **presets,
    }

    # Deduplicate execution by canonical config tuple so identical presets aren't recomputed twice
    unique_runs: dict[str, list[dict[str, Any]]] = {}
    config_by_key: dict[str, ADCOv13Config] = {}
    alias_to_key: dict[str, str] = {}

    for name, cfg in all_configs.items():
        ckey = f"{cfg.edge_strategy.value}__{cfg.test_strategy.value}__{cfg.stopping_strategy.value}"
        alias_to_key[name] = ckey
        if ckey not in config_by_key:
            config_by_key[ckey] = cfg

    for ckey, cfg in config_by_key.items():
        engine = ADCOv13Engine(config=cfg)
        rows: list[dict[str, Any]] = []
        for t in tasks:
            tid = t["task_id"]
            tkind = CAT_TO_KIND[t["category"]]
            lbl = labels[tid]
            for b in (1000, 4000):
                res = engine.build_context(
                    graph=graph,
                    task_text=t["prompt"],
                    token_budget=b,
                    task_kind=tkind,
                    precomputed_intel=intel_by_task[tid],
                )
                ret_eval = _eval_retrieval(
                    lbl["expected_files"],
                    lbl["expected_symbols"],
                    res.selected_files,
                    res.selected_symbols,
                    res.rendered_text,
                )
                m = res.to_metrics_dict()
                m["task_id"] = tid
                m["category"] = t["category"]
                m["warm_total_seconds"] = round(intel_times[tid] + res.selection_seconds, 4)
                m.update(ret_eval)
                rows.append(m)
        unique_runs[ckey] = rows

    # Aggregate helper relative to V0 reference
    v0_rows = unique_runs[alias_to_key["V0"]]
    v0_toks_by_pair = {(r["task_id"], r["token_budget"]): r["total_tokens"] for r in v0_rows}

    def summarize(name: str) -> dict[str, Any]:
        rows = unique_runs[alias_to_key[name]]
        toks = [r["total_tokens"] for r in rows]
        v0_sum = sum(v0_toks_by_pair[(r["task_id"], r["token_budget"])] for r in rows)
        red_pcts = [
            (v0_toks_by_pair[(r["task_id"], r["token_budget"])] - r["total_tokens"])
            / max(1, v0_toks_by_pair[(r["task_id"], r["token_budget"])])
            * 100.0
            for r in rows
        ]
        ci_lo, ci_hi = _paired_ci95(red_pcts)
        lats = sorted(r["warm_total_seconds"] for r in rows)
        p95 = lats[int(0.95 * len(lats))]
        return {
            "name": name,
            "config": all_configs[name].to_dict(),
            "runs": len(rows),
            "total_tokens": sum(toks),
            "mean_tokens": round(statistics.mean(toks), 1),
            "median_tokens": round(statistics.median(toks), 1),
            "sd_tokens": round(statistics.stdev(toks), 1),
            "token_reduction_vs_v0_pct": round((v0_sum - sum(toks)) / max(1, v0_sum) * 100.0, 2),
            "mean_paired_reduction_pct": round(statistics.mean(red_pcts), 2),
            "paired_reduction_ci95": [ci_lo, ci_hi],
            "mean_budget_util_pct": round(statistics.mean(r["budget_utilization_pct"] for r in rows), 2),
            "total_edge_tokens": sum(r["edge_tokens"] for r in rows),
            "mean_edge_pct": round(statistics.mean(r["edge_token_pct"] for r in rows), 2),
            "total_induced_edges": sum(r["total_induced_edges"] for r in rows),
            "total_represented_edges": sum(r["represented_edges"] for r in rows),
            "total_omitted_edges": sum(r["omitted_edges"] for r in rows),
            "total_test_tokens": sum(r["test_tokens_count"] for r in rows),
            "mean_test_pct": round(statistics.mean(r["test_token_pct"] for r in rows), 2),
            "total_test_blocks": sum(r["test_blocks_count"] for r in rows),
            "mean_num_files": round(statistics.mean(r["num_files"] for r in rows), 2),
            "mean_num_blocks": round(statistics.mean(r["num_blocks"] for r in rows), 2),
            "mean_file_recall": round(statistics.mean(r["file_recall"] for r in rows), 4),
            "mean_file_precision": round(statistics.mean(r["file_precision"] for r in rows), 4),
            "mean_file_f1": round(statistics.mean(r["file_f1"] for r in rows), 4),
            "mean_symbol_recall": round(statistics.mean(r["symbol_recall"] for r in rows), 4),
            "mean_symbol_precision": round(statistics.mean(r["symbol_precision"] for r in rows), 4),
            "mean_symbol_f1": round(statistics.mean(r["symbol_f1"] for r in rows), 4),
            "stopping_reasons": dict(Counter(r["stopping_reason"] for r in rows)),
            "mean_warm_seconds": round(statistics.mean(lats), 3),
            "median_warm_seconds": round(statistics.median(lats), 3),
            "p95_warm_seconds": round(p95, 3),
            "max_warm_seconds": round(max(lats), 3),
            "mean_selection_seconds": round(statistics.mean(r["selection_seconds"] for r in rows), 4),
        }

    rss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1)
    summary_payload: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "django_root": str(django_root),
        "graph_load_seconds": round(t_load, 3),
        "cold_start_index_seconds": round(cold_start_s, 3),
        "warm_intel_mean_seconds": round(statistics.mean(intel_times.values()), 3),
        "peak_rss_mb": rss_mb,
        "study_rq_a_edges": [summarize(k) for k in ("EDGE_A_VERBOSE", "EDGE_B_QNAME", "EDGE_C_GROUPED", "EDGE_D_TOPK")],
        "study_rq_b_tests": [summarize(k) for k in ("TEST_A_DEFAULT", "TEST_B_INTENT", "TEST_C_RELEVANCE", "TEST_D_CONDITIONAL")],
        "study_rq_c_stopping": [summarize(k) for k in ("STOP_A_FILL", "STOP_B_MARGINAL", "STOP_C_COVERAGE", "STOP_D_COMBINED")],
        "study_v0_to_v7": [summarize(f"V{i}") for i in range(8)],
    }

    # Persist configs, raw runs, metrics CSV, and SHA-256 checksums
    (out_root / "configs" / "ablation_configs.json").write_text(
        json.dumps({k: v.to_dict() for k, v in all_configs.items()}, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_root / "raw" / "all_runs.json").write_text(
        json.dumps(unique_runs, indent=2) + "\n", encoding="utf-8"
    )
    (out_root / "metrics" / "summary.json").write_text(
        json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8"
    )

    csv_path = out_root / "metrics" / "v0_to_v7_summary.csv"
    csv_fields = [
        "name", "total_tokens", "mean_tokens", "token_reduction_vs_v0_pct",
        "mean_budget_util_pct", "total_edge_tokens", "mean_edge_pct",
        "total_test_tokens", "mean_test_pct", "mean_file_recall", "mean_file_precision",
        "mean_file_f1", "mean_symbol_recall", "mean_symbol_precision", "mean_symbol_f1",
        "mean_warm_seconds", "median_warm_seconds", "p95_warm_seconds",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=csv_fields)
        w.writeheader()
        for row in summary_payload["study_v0_to_v7"]:
            w.writerow({k: row[k] for k in csv_fields})

    checksums = {}
    for p in (
        out_root / "configs" / "ablation_configs.json",
        out_root / "raw" / "all_runs.json",
        out_root / "metrics" / "summary.json",
        csv_path,
    ):
        checksums[str(p.relative_to(out_root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    (out_root / "checksums" / "sha256.json").write_text(
        json.dumps(checksums, indent=2) + "\n", encoding="utf-8"
    )
    return summary_payload


if __name__ == "__main__":
    res = run_offline_django_studies(
        django_root=Path.home() / "GraphLox-Live-Experiment/django",
        tasks_path=Path.home() / "GraphLox-Live-Experiment/research/live_demo_django/tasks/tasks.json",
        labels_path=Path.home() / "GraphLox-Live-Experiment/research/live_demo_django/tasks/evaluation_labels.json",
        out_root=Path("/Users/asifrec/Desktop/graphlox/experiments/adco_v13"),
    )
    for label, key in [
        ("RQ-A EDGES", "study_rq_a_edges"),
        ("RQ-B TESTS", "study_rq_b_tests"),
        ("RQ-C STOPPING", "study_rq_c_stopping"),
        ("V0-V7 ABLATION", "study_v0_to_v7"),
    ]:
        print(f"\n=== {label} ===")
        for r in res[key]:
            print(
                f"{r['name']:18s} | tok={r['total_tokens']:6d} ({r['token_reduction_vs_v0_pct']:+6.2f}%) "
                f"| util={r['mean_budget_util_pct']:5.1f}% | edge={r['mean_edge_pct']:4.1f}% "
                f"| test={r['mean_test_pct']:4.1f}% | fR={r['mean_file_recall']*100:4.1f}% fF1={r['mean_file_f1']*100:4.1f}% "
                f"| sR={r['mean_symbol_recall']*100:4.1f}% sF1={r['mean_symbol_f1']*100:4.1f}% "
                f"| lat={r['mean_warm_seconds']:.2f}s | stop={r['stopping_reasons']}"
            )
