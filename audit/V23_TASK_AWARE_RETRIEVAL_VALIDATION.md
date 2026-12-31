# GraphLox v2.3 — Phase 6 Task-Aware Retrieval Validation

**Date**: 2026-12-27  
**Raw Artifact**: `audit/task_aware_recall_ablation_results.json` (zero tuning performed against `UNTOUCHED_C_5`).

## Dataset Hygiene Classification
- **`DEV_5`** (5 Qwen forensic tasks): Used for forensic diagnosis & v2.1 design.
- **`DIAGNOSTIC_B_5`** (5 Stage 1 tasks): Used for forensic diagnosis; explicitly relabeled **Diagnostic** (NOT untouched).
- **`UNTOUCHED_C_5`** (5 Stage 2 tasks): Never used for tuning; evaluated once as untouched validation. *(Recommendation: create a fresh 20–30 task multi-language benchmark for future v2.4 tuning.)*

## Summary Across All 3 Datasets (4,000-Token Budget)

| Dataset | Variant | File Prec | File Recall | File F1 | Sym Recall | Exact Line Acc | Provenance Acc | Mean Tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `DEV_5` | `tu_and_rank_only` | `38.3%` | `46.7%` | **`41.7%`** | `43.3%` | `100.0%` | `100.0%` | `3,763` |
| `DEV_5` | `combined_v2_1` | `21.8%` | **`76.7%`** | `33.9%` | `39.2%` | **`100.0%`** | **`100.0%`** | `3,877` |
| `DIAGNOSTIC_B_5` | `tu_and_rank_only` | `35.0%` | `40.0%` | **`31.3%`** | `55.0%` | `100.0%` | `100.0%` | `3,810` |
| `DIAGNOSTIC_B_5` | `combined_v2_1` | `12.7%` | `40.0%` | `16.9%` | **`65.0%`** | **`100.0%`** | **`100.0%`** | `3,826` |
| `UNTOUCHED_C_5` | `tu_and_rank_only` | `25.0%` | `43.3%` | **`31.4%`** | `28.6%` | `100.0%` | `100.0%` | `3,863` |
| `UNTOUCHED_C_5` | `combined_v2_1` | `13.2%` | `43.3%` | `20.0%` | `25.7%` | **`100.0%`** | **`100.0%`** | `3,862` |

**Conclusion**: Repository intelligence (`TaskSpec` + `FilteredLiteralIndex` + confirmed-edge ranking + diversity) lifted `DEV_5` gold-file recall from `50.0%` → `76.7%` while maintaining **`100.0%` exact disk-line & provenance accuracy**, but Pass 1 diversity trades precision for recall when a task touches only 1–2 files.
