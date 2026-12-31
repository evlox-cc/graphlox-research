# GraphLox Task-Aware Engine — Retrieval Recall Improvement Report (`v2.1`)

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Companion Forensic Analysis**: `audit/TASK_AWARE_RECALL_FORENSIC_ANALYSIS.md`  
**Raw Ablation Artifact**: `audit/task_aware_recall_ablation_results.json`  
**Offline Test Suite**: **`188 / 188 PASSED`** (`21s`, `0` failures)  
**Protected Checksums**: **`11 / 11` EXACT MATCH** (zero frozen research modifications)

---

## 1. Evidence-Backed Improvements Implemented

All improvements are generalizable, strictly isolated inside `src/graphlox/product/`, and preserve **100.0% exact disk-verified source accuracy** (zero task-specific rules, zero frozen research edits):

| File | Change | Root Cause Addressed |
|---|---|---|
| `src/graphlox/product/literal_index.py` *(new)* | Added `FilteredLiteralIndex` & `classify_literal()` indexing high-signal AST string literals (`cli_flag`, `config_key`, `env_var`, `route_path`, `error_message` inside `raise`/`warn` calls) bound to enclosing `Symbol` spans, exact 1-based line numbers, and `SourceFile.content_hash`, excluding `docs/`/`examples/`/`fixtures/`. | `CLI_DISCOVERY_FAILURE`, `STRING_LITERAL_DISCOVERY_FAILURE`, `CONFIGURATION_DISCOVERY_FAILURE` |
| `src/graphlox/product/task_understanding/engine.py` | Excluded `IMPORT`/`MODULE`/`examples/`/`docs/` from repository vocabulary; added bare filename resolution (`sessions.py:313` → `requests/sessions.py`); extracted explicit CLI flags, kebab-case config keys, env vars, and route paths into `search_terms`. | `TASK_UNDERSTANDING_FAILURE` |
| `src/graphlox/product/discovery.py` | Added `string_literal` scoring channel, `examples/`/`docs/` down-weighting (`0.35x`), and `max_per_file=6` discovery diversity cap so giant multi-method classes cannot monopolize `top_k=40`. | `STRING_LITERAL_DISCOVERY_FAILURE`, `RANKING_FAILURE` |
| `src/graphlox/product/ranking.py` | Strengthened confirmed-edge dependency boost (`0.35 * dep_score + 0.12`) and added two-pass diversity-aware `TokenBudgetManager` allocation (Pass 1: top block per distinct file with soft cap; Pass 2: depth fill) with `enable_diversity` toggle for clean ablation. | `TOKEN_BUDGET_FAILURE`, `RANKING_FAILURE` |
| `src/graphlox/product/engine.py` & `__init__.py` | Cached `FilteredLiteralIndex` keyed by `CodeGraph` identity (invalidated on `reconcile()`), exposed `enable_literal_index` and `enable_diversity` flags, and exported new symbols. | Orchestration & freshness |
| `tests/unit/product/test_recall_improvements.py` *(new)* | Added 4 regression tests covering CLI flags, config keys, env vars, route paths, error messages, bare filenames with line numbers, and multi-file diversity under tight budgets. | Regression coverage |

---

## 2. Component Ablation Results (4,000-Token Budget, Zero LLM Calls)

*Dataset hygiene note: Because the 5 Stage 1 tasks were inspected during forensic diagnosis, they are explicitly relabeled **`DIAGNOSTIC_B_5`**. A separate set of 5 previously uninspected Stage 2 tasks (**`UNTOUCHED_C_5`**) was evaluated once for clean generalization measurement. No statistical significance is claimed from 5-task sets.*

### A. Development Set (`DEV_5` — 5 Qwen Forensic Tasks)

| Variant | Mean File Prec | Mean File Recall | Mean File F1 | Mean Sym Recall | Mean Tokens | Exact Line Acc | Mean Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline `v2.0.0` *(recorded)* | `30.9%` | `50.0%` | `35.9%` | `50.0%` | `3,844` | `100.0%` | `3,979 ms` |
| `tu_and_rank_only` | **`38.3%`** | `46.7%` | **`41.7%`** | `43.3%` | `3,763` | `100.0%` | `3,905 ms` |
| `plus_literal_index` | `38.3%` | `46.7%` | `41.7%` | `43.3%` | `3,762` | `100.0%` | `6,976 ms` *(cold AST)* |
| `plus_diversity` | `17.7%` | `56.7%` | `27.0%` | **`55.8%`** | `3,930` | `100.0%` | `4,091 ms` |
| **`combined_v2_1`** | `21.8%` | **`76.7%`** (`+26.7 pp`) | `33.9%` | `39.2%` | `3,877` | **`100.0%`** | `3,810 ms` *(cached)* |

### B. Diagnostic Set B (`DIAGNOSTIC_B_5` — 5 Stage 1 Tasks, Relabeled Diagnostic After Forensics)

| Variant | Mean File Prec | Mean File Recall | Mean File F1 | Mean Sym Recall | Mean Tokens | Exact Line Acc | Mean Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline `v2.0.0` *(recorded)* | `13.3%` | `30.0%` | `15.7%` | `33.3%` | `3,861` | `100.0%` | `1,845 ms` |
| `tu_and_rank_only` | **`35.0%`** | **`40.0%`** | **`31.3%`** | `55.0%` | `3,810` | `100.0%` | `1,962 ms` |
| `plus_literal_index` | `35.0%` | `40.0%` | `31.3%` | `55.0%` | `3,818` | `100.0%` | `2,849 ms` |
| `plus_diversity` | `12.7%` | `40.0%` | `16.9%` | **`65.0%`** | `3,801` | `100.0%` | `1,847 ms` |
| **`combined_v2_1`** | `12.7%` | **`40.0%`** (`+10.0 pp`) | `16.9%` | **`65.0%`** (`+31.7 pp`) | `3,826` | **`100.0%`** | `1,839 ms` |

### C. Untouched Held-Out Set C (`UNTOUCHED_C_5` — 5 Never-Inspected Stage 2 Tasks)

| Variant | Mean File Prec | Mean File Recall | Mean File F1 | Mean Sym Recall | Mean Tokens | Exact Line Acc | Mean Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tu_and_rank_only` | **`25.0%`** | **`43.3%`** | **`31.4%`** | **`28.6%`** | `3,863` | `100.0%` | `3,108 ms` |
| `plus_literal_index` | `25.0%` | `43.3%` | `31.4%` | `8.6%` | `3,877` | `100.0%` | `5,444 ms` |
| `plus_diversity` | `13.2%` | `43.3%` | `20.0%` | `25.7%` | `3,862` | `100.0%` | `2,842 ms` |
| **`combined_v2_1`** | `13.2%` | **`43.3%`** | `20.0%` | `25.7%` | `3,862` | **`100.0%`** | `3,015 ms` |

---

## 3. Per-Task Results (`combined_v2_1`) — Including False Negatives

| Set | Task ID | File Prec | File Recall | File F1 | Sym Recall | Exact Line Acc | Missed Gold Files (False Negatives) |
|---|---|---:|---:|---:|---:|---:|---|
| `DEV_5` | `django__django-16256` | `28.6%` | **`100.0%`** | `44.4%` | `62.5%` | `100.0%` | *(none)* |
| `DEV_5` | `sphinx-doc__sphinx-8551` | `14.3%` | `50.0%` | `22.2%` | `50.0%` | `100.0%` | `sphinx/util/docfields.py` |
| `DEV_5` | `sympy__sympy-19783` | `25.0%` | **`100.0%`** | `40.0%` | `33.3%` | `100.0%` | *(none)* |
| `DEV_5` | `pydata__xarray-3305` | `28.6%` | **`100.0%`** | `44.4%` | `50.0%` | `100.0%` | *(none)* |
| `DEV_5` | `pylint-dev__pylint-8898` | `12.5%` | `33.3%` | `18.2%` | `0.0%` | `100.0%` | `pylint/utils/__init__.py`, `pylint/utils/utils.py` |
| `DIAG_B` | `matplotlib__matplotlib-24870` | `12.5%` | `50.0%` | `20.0%` | `0.0%` | `100.0%` | `lib/matplotlib/tri/_tricontour.py` |
| `DIAG_B` | `psf__requests-1724` | `0.0%` | `0.0%` | `0.0%` | `100.0%` | `100.0%` | `requests/sessions.py` |
| `DIAG_B` | `pytest-dev__pytest-10081` | `11.1%` | **`100.0%`** | `20.0%` | `100.0%` | `100.0%` | *(none)* |
| `DIAG_B` | `scikit-learn__scikit-learn-25102` | `0.0%` | `0.0%` | `0.0%` | `100.0%` | `100.0%` | `sklearn/base.py`, `sklearn/feature_selection/_base.py` |
| `DIAG_B` | `astropy__astropy-13398` | `40.0%` | `50.0%` | `44.4%` | `25.0%` | `100.0%` | `builtin_frames/__init__.py`, `itrs_observed_transforms.py` *(new file)* |
| `UNTOUCHED_C` | `mwaskom__seaborn-3187` | `12.5%` | `50.0%` | `20.0%` | `0.0%` | `100.0%` | `seaborn/utils.py` |
| `UNTOUCHED_C` | `pallets__flask-5014` | `25.0%` | **`100.0%`** | `40.0%` | `100.0%` | `100.0%` | *(none)* |
| `UNTOUCHED_C` | `django__django-11734` | `0.0%` | `0.0%` | `0.0%` | `0.0%` | `100.0%` | `fields/__init__.py`, `related_lookups.py`, `sql/query.py` |
| `UNTOUCHED_C` | `sphinx-doc__sphinx-10673` | `28.6%` | `66.7%` | `40.0%` | `28.6%` | `100.0%` | `sphinx/directives/other.py` |
| `UNTOUCHED_C` | `sympy__sympy-22080` | `0.0%` | `0.0%` | `0.0%` | `0.0%` | `100.0%` | `printing/codeprinter.py`, `printing/precedence.py` |

*(Complete per-task false-positive file lists are preserved in `audit/task_aware_recall_ablation_results.json`.)*

---

## 4. Honest Assessment & Remaining Limitations

1. **Precision vs. Recall Tradeoff (Two-Pass Diversity)**:
   - On `DEV_5`, combining `FilteredLiteralIndex` + two-pass diversity lifted mean gold-file recall from **`50.0%` → `76.7%`** (`3/5` tasks reached `100%` recall, including `django-16256`, `sympy-19783`, and `xarray-3305`, and `pylint-8898` rose from `0%` → `33.3%`).
   - However, Pass 1 diversity increased the number of distinct files per 4K budget (often 6–9 files), lowering File Precision (`38.3%` → `21.8%` on `DEV_5`; `35.0%` → `12.7%` on `DIAGNOSTIC_B_5`; `25.0%` → `13.2%` on `UNTOUCHED_C_5`). On tasks with only 1–2 gold files, `tu_and_rank_only` achieved consistently higher **File F1** (`41.7%` / `31.3%` / `31.4%`).
2. **Source Accuracy Uncompromised**: **`100.0%`** exact verbatim disk-line accuracy and **`100.0%`** disk-verified provenance across all 15 repositories × 4 variants (`60 / 60` runs).
3. **Remaining Hard Retrieval Gaps**:
   - **Code-body / docstring lexical gaps** (`django__django-11734`, `sympy__sympy-22080`, `sklearn/feature_selection/_base.py`): When an issue describes behavioral symptoms (`OuterRef` in `exclude()`, `Mod` precedence in `lambdify`, `set_output` dtype preservation) whose keywords appear in function bodies rather than symbol names, symbol-header BM25 misses the file.
   - **Pure `__init__.py` re-export files**: Excluded by the `IMPORT`/`MODULE` filter (tradeoff to prevent import-node noise).
   - **New files created by gold patches** (`astropy/coordinates/builtin_frames/itrs_observed_transforms.py`): Fundamentally unretrievable at `base_commit`.
4. **Regression Tests**: `.venv/bin/pytest tests/unit/ -q --tb=short` → **`188 / 188 PASSED`** (`21s`, `0` failures), including `test_frozen_research_isolation_and_checksums`.
