# GraphLox — Coding Reliability Checkpoint 01 (Development Split, `N = 10`)

**Date**: 2026-12-28 | **Candidate**: `v28-coding-reliability-candidate-01` (`2.8.1-coding-rc1`)  
**Raw Data**: `development/dev10_cr_both_results.csv`, `development/dev10_cr_both_summary.json`, `development/prompt_study_dev4_summary.json`  
**Protected Checksums**: **`11 / 11` protected + `3 / 3` frozen v2.8 VERIFIED INTACT** (`integrity/checksums_log.jsonl`)

---

## 1. Tasks Evaluated (`10` Repositories, Identical to `ollama_dev_10`)

`astropy__astropy-13398`, `django__django-16256`, `matplotlib__matplotlib-24870`, `mwaskom__seaborn-3187`, `psf__requests-1921`, `pydata__xarray-3993`, `pylint-dev__pylint-4551`, `pytest-dev__pytest-8399`, `scikit-learn__scikit-learn-10297`, `sphinx-doc__sphinx-10673`.

## 2. Before vs After Development Results (`qwen2.5-coder:7b`, `2,000` Tokens, Official SWE-bench Docker)

| Condition | File Recall | Gold-Sym Line Cov | Valid Diffs | Applied Patches | Official Docker Runs | Official `fail_to_pass` Resolved | Mean Prompt / Compl Tokens | Mean Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_bm25_baseline + P1` (Historical) | 23.3% | 12.5% | 7/10 | 1/10 (10%) | 1/10 | 0/10 | 2,695 / 307 | 102.8 s |
| `C_graphlox_v27 + P1` (Historical) | 30.8% | 6.6% | 5/10 | 1/10 (10%) | 1/10 | 0/10 | 2,718 / 278 | 93.4 s |
| `D_graphlox_v28 + P1` (Historical Frozen) | 45.8% | 8.6% | 4/10 | **0/10 (0%)** | **0/10** | **0/10** | 2,715 / 267 | 90.9 s |
| **`E_coding_reliability + P1` (Context Fix)** | 45.8% | **15.1%** | **6/10** | **2/10 (20%)** | **2/10** | 0/10 | 2,735 / 305 | 105.9 s |
| **`E_coding_reliability + P3` (Context + S/R Compiler)** | 45.8% | **15.1%** | 4/10 | **4/10 (40%)** | **4/10** | **1/10 (`sklearn-10297`)** | 2,856 / 312 | 109.8 s |

## 3. Fixes Verified & Regression Check

- `RC-CODE-01A` (`"example"` prose bug): `seaborn-3187` file recall `0.00 -> 0.50`.
- `RC-CODE-02A` (AST class/file drill-down + complete-function packing): Dev `GoldSymLineCov` `8.6% -> 15.1%` @ 2K (`1.76×`), `17.9% -> 27.1%` @ 4K (`1.51×`); irrelevant ratio `-10.2 pp` @ 2K.
- `RC-CODE-05`/`07` (Deterministic validator + verbatim `SEARCH/REPLACE` with unique uniform-indent compiler): lifted clean patch application **`0/10 -> 4/10` (`40%`)**, lifted official Docker execution **`0/10 -> 4/10`**, and resolved **`scikit-learn__scikit-learn-10297` (`29/29` official SWE-bench tests PASSED, exit code `0`)**!
- `RC-11` (Incremental lexical SQLite sync): Django 1-file edit `10,145 ms -> 4,603 ms` (`2.20×` faster), `100%` clean-rebuild equivalence.
- Full offline unit suite: **`231 / 231` passed** (zero regressions).

## 4. Remaining Failures (`9 / 10` Unresolved on Dev)

- `3 / 10` (`requests-1921`, `pylint-4551`, `astropy-13398` partial): retrieval/line coverage (`RC-CODE-01`/`02`).
- `6 / 10` (`P3` compile rejections): `7B` paraphrased non-existent code inside `<<<SEARCH` (`RC-CODE-04`/`05`).
- `3 / 4` applied `P3` patches (`matplotlib-24870`, `requests-1921`, `pytest-8399`): compiled and applied cleanly, executed official Docker tests, and failed `fail_to_pass` logic (`RC-CODE-04`/`08` — genuine 7B reasoning/implementation errors).

## 5. Checkpoint Decision

**PROCEED TO UNSEEN VALIDATION GATE (`val5_gate`)** with zero further code changes, comparing `Frozen v2.8 + P1` vs `E_coding_reliability + P1` vs `E_coding_reliability + P3` on `5` deterministic unseen Validation tasks across `5` distinct repositories.
