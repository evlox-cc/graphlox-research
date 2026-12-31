# GraphLox — Coding Reliability Development Evaluation (`N = 10` Multi-Repo Tasks)

**Date**: 2026-12-28 | **Candidate**: `v28-coding-reliability-candidate-01` (`2.8.1-coding-rc1`)  
**Raw Data**: `development/dev10_cr_both_results.csv`, `development/dev10_cr_both_summary.json`, `checkpoints/CODING_CHECKPOINT_01.md`  
**Model & Harness**: `qwen2.5-coder:7b` (`Q4_K_M`, Ollama local CPU), `2,000`-token budget, official SWE-bench Docker images with official held-out `test_patch` diffs (`resolved_official_f2p`).

---

## 1. Aggregate Development Comparison Across All 10 Repositories

| System + Protocol | File Recall | Gold-Sym Line Cov | Irrel Ratio | Valid Diffs | Cleanly Applied | Official Docker Tests Run | Official `fail_to_pass` Resolved | Mean Prompt / Compl Tokens | Mean Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BM25 + P1` *(Historical)* | 23.3% | 12.5% | 67.6% | 7/10 | 1/10 (10%) | 1/10 | 0/10 | 2,695 / 307 | 102.8 s |
| `v2.7 + P1` *(Historical)* | 30.8% | 6.6% | 73.8% | 5/10 | 1/10 (10%) | 1/10 | 0/10 | 2,718 / 278 | 93.4 s |
| `Frozen v2.8 + P1` *(Historical)* | 45.8% | 8.6% | 64.1% | 4/10 | **0/10 (0%)** | **0/10** | **0/10** | 2,715 / 267 | 90.9 s |
| **`v28-CR + P1` *(Context Fix Only)*** | 45.8% | **15.1%** | **53.9%** | **6/10** | **2/10 (20%)** | **2/10** | 0/10 | 2,735 / 305 | 105.9 s |
| **`v28-CR + P3` *(Context + S/R Compiler)*** | 45.8% | **15.1%** | **53.9%** | 4/10 | **4/10 (40%)** | **4/10** | **1/10 (10%)** | 2,856 / 312 | 109.8 s |

---

## 2. Per-Task Development Matrix (`10` Distinct Repositories)

| Task ID | Repo | Frozen v2.8 + P1 | `v28-CR + P1` (Context Fix Only) | `v28-CR + P3` (Context + S/R Compiler) |
|---|---|---|---|---|
| `astropy__astropy-13398` | `astropy` | `patch_application_failure` | `validation_or_compile_failure` | `validation_or_compile_failure` |
| `django__django-16256` | `django` | `validation_failure` | `validation_or_compile_failure` | `validation_or_compile_failure` |
| `matplotlib__matplotlib-24870` | `matplotlib` | `validation_failure` | `validation_or_compile_failure` | **`test_failure` (APPLIED + Docker run!)** |
| `mwaskom__seaborn-3187` | `seaborn` | `patch_application_failure` | `patch_application_failure` | `validation_or_compile_failure` |
| `psf__requests-1921` | `requests` | `validation_failure` | `patch_application_failure` | **`test_failure` (APPLIED + Docker run!)** |
| `pydata__xarray-3993` | `xarray` | `patch_application_failure` | **`test_failure` (APPLIED + Docker run!)** | `validation_or_compile_failure` |
| `pylint-dev__pylint-4551` | `pylint` | `validation_failure` | `patch_application_failure` | `validation_or_compile_failure` |
| `pytest-dev__pytest-8399` | `pytest` | `patch_application_failure` | `patch_application_failure` | **`test_failure` (APPLIED + Docker run!)** |
| `scikit-learn__scikit-learn-10297` | `sklearn` | `validation_failure` | **`test_failure` (APPLIED, 28/29 passed!)** | **`resolved_official_f2p` (29/29 PASSED!)** |
| `sphinx-doc__sphinx-10673` | `sphinx` | `validation_failure` | `validation_or_compile_failure` | `validation_or_compile_failure` |

---

## 3. Causal Isolation Takeaways from Development

1. **Context Construction Fix (`CR-01` + `CR-02`) Alone Had Immediate Downstream Impact**: Holding the prompt (`P1`) and 7B model completely fixed, lifting exact gold-symbol source-line coverage (`8.6% -> 15.1%`) lifted `P1` valid diffs `4/10 -> 6/10` and clean application **`0/10 -> 2/10`**.
2. **Combining Context Fix + Deterministic Verbatim S/R Compiler (`CR-03`) Doubled Application Again & Unlocked First Official SWE-bench Resolution**: `v28-CR + P3` achieved **`4/10` (`40%`) cleanly applied & Docker-tested patches** (vs `0/10` Frozen v2.8, `1/10` BM25/v2.7) and **`1/10` authentic official SWE-bench `fail_to_pass` resolution (`scikit-learn__scikit-learn-10297`, `29/29` passed)**!
3. **Clear Remaining Ceiling**: `3/4` applied `P3` patches (`matplotlib-24870`, `requests-1921`, `pytest-8399`) reached Docker test execution and failed due to incomplete/wrong 7B bug logic (`RC-CODE-04`), while `6/10` `P3` attempts paraphrased non-existent code in `<<<SEARCH`. Advancing untouched to the **Unseen Validation Gate (`val5_gate`)** to test true generalization!
