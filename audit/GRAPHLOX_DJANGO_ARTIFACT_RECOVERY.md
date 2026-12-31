# GraphLox — Django Benchmark Artifact Recovery Report

**Date**: 2026-12-25  
**Recovery Status**: **100% RECOVERED AND INTEGRITY-VERIFIED**

## Locations Discovered
1. **Primary Experiment Directory**: `/Users/asifrec/GraphLox-Live-Experiment/research/live_demo_django/`
2. **Desktop Mirror Copy**: `/Users/asifrec/Desktop/GraphLox_Django_Benchmark_Results/` (`6.9 MB`, complete copy)
3. **Cloned Django Repo & SQLite Index**: `/Users/asifrec/GraphLox-Live-Experiment/django/` (commit `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`, `.graphlox/graphlox.db`)

## Recovered Artifact Inventory

| Artifact Category | Path (under `live_demo_django/`) | Count / Status | Integrity Verified? |
|---|---|---|---|
| Frozen Tasks | `tasks/tasks.json` | 15 tasks | **Yes** (`00277d243dcec9a85a291c7316b8ea69594c64bdea23d52d1c531078ae47c19b`) |
| Evaluation Labels | `tasks/evaluation_labels.json` | 15 label sets | **Yes** (`345421fb123426f6b3907f1a4dade446dcc29a47f21fba685309709e198ae47a`) |
| Per-Run Telemetry & Contexts | `runs/task_001..015/{baseline,graphlox}_{1000,4000}/` | **60 / 60 `metrics.json`** (`request.json`, `response.json`, `context.txt`, `result.md`) | **Yes** (`0` missing core files) |
| Patches & Test Logs | `patches/` & `test_logs/` | 39 extracted patches + isolated worktree verification/regression logs | **Yes** |
| Aggregated Results | `results/` | `summary.json`, `runs.jsonl`, `task_results.csv`, `token_comparison.csv`, `retrieval_quality.csv`, `task_success.csv`, `failures.json`, `comparison.md` | **Yes** |
| Interactive Dashboard | `dashboard/` | `index.html` + `data.json` (`2.35 MB`) | **Yes** |
| Reports | `reports/` | `FINAL_EXPERIMENT_REPORT.md`, `LIMITATIONS.md`, `REPRODUCIBILITY.md`, `DJANGO_EXPERIMENT_FAILURE_ANALYSIS.md` | **Yes** |

## Why Previously Unlocated
The artifacts were placed in `~/GraphLox-Live-Experiment/` rather than inside `/Users/asifrec/Desktop/graphlox` to obey the strict non-modification rule for the GraphLox repository. None of the evidence is missing or `UNKNOWN`.
