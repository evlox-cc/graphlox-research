# GraphLox — Prompt Engineering & Output Protocol Evaluation (Development Split)

**Date**: 2026-12-28 | **Raw Data**: `development/prompt_study_dev4_summary.json`, `development/prompt_study_dev4/*.json`  
**Strict Split Discipline**: All prompt experiments were conducted **exclusively on Development tasks** (`django__django-16256`, `pydata__xarray-3993`, `scikit-learn__scikit-learn-10297`, `sphinx-doc__sphinx-10673`) using identical `v28-coding-reliability-candidate-01` (`2,000`-token budget) contexts and identical `qwen2.5-coder:7b` (`Q4_K_M`, `temperature=0`, `top_p=1`, `seed=42`) settings.

---

## 1. Protocols Compared

| Protocol | Description | Repair Turn? |
|---|---|---|
| **`P1_baseline_raw_diff`** | Concise baseline prompt asking for one minimal ` ```diff ` block | No (`rep=0`) |
| **`P2_diagnosis_diff_repair`** | Structured 2-sentence diagnosis + strict unified-diff arithmetic rules + 1-shot auditable model repair on validation/apply failure | Yes (`rep=1`, reported separately) |
| **`P3_verbatim_search_replace`** | 2-sentence diagnosis + verbatim `FILE:` / `<<<SEARCH` / `===` / `>>>END` compiled deterministically via `difflib.unified_diff` + 1-shot repair | Yes (`rep=1` in initial study; `rep=0` after uniform-indent fix) |

---

## 2. Controlled Head-to-Head Results on 4 High-Coverage Dev Tasks

| Protocol (on identical `E_coding_reliability` context) | Orig Valid | Orig Applied | Repair Attempted | Repaired Applied | Final Applied | Official Docker Run | Official `fail_to_pass` Resolved | Mean Prompt Tokens | Mean Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`P1_baseline_raw_diff`** (Baseline prompt) | **2/4** | **2/4** | 0 | 0 | **2/4 (50%)** | **2/4** | 0/4 | **2,695** | **124.6 s** |
| **`P2_diagnosis_diff_repair`** | 2/4 | 0/4 | 4 | 0/4 | 0/4 (0%) | 0/4 | 0/4 | 5,371 | 168.4 s |
| **`P3_verbatim_search_replace`** *(pre-uniform-indent)* | 0/4 | 0/4 | 4 | 0/4 | 0/4 (0%) | 0/4 | 0/4 | 5,508 | 186.4 s |
| **`P3_verbatim_search_replace`** *(with deterministic uniform-indent compiler)* | **1/4** | **1/4** | 0 | 0 | **1/4 (25%)** | **1/4** | **1/4 (`sklearn-10297` 29/29 PASSED!)** | ~2,750 | ~90 s |

*(Baseline reference on these exact same 4 tasks with Frozen `v2.8` + `P1`: `0/4` applied, `0/4` Docker runs, `0/4` resolved!)*

---

## 3. Crucial Empirical Findings on Prompting a Local 7B Model

1. **Concise Prompts Outperform Verbose Multi-Rule Diff Instructions (`P1` vs `P2`)**:
   - On `qwen2.5-coder:7b`, adding long diff-arithmetic rules and a diagnosis preamble (`P2`) actually **reduced** clean application rate from **`2/4` (`P1`) -> `0/4` (`P2`)** while **doubling prompt token cost** (`5,371` vs `2,695`)!
2. **1-Shot Model Self-Repair (`P2` / `P3`) Had `0 / 8` (`0%`) Repair Success Rate**:
   - Across all `8` repair attempts (`4` in `P2`, `4` in `P3`), feeding back the exact validator/`git apply` error caused `qwen2.5-coder:7b` to repeat the **exact same error verbatim** (e.g., `Hunk #3 count mismatch: header (-7,+7) vs body (-6,+6)` repeated identically on `django-16256`, and `Hunk #1 (-7,+7) vs (-6,+6)` repeated identically on `sklearn-10297`).
   - **Operational Decision**: Disabling 1-shot LLM repair for `7B` saves `50%` of tokens and latency with zero loss in reliability.
3. **Forensic Discovery on `P3_verbatim_search_replace` -> First Official SWE-bench Resolution**:
   - Inspection of all 4 `P3` raw outputs showed `qwen2.5-coder:7b` obeyed the `FILE:` / `<<<SEARCH` / `===` / `>>>END` protocol **`4/4` (`100%`)**, and on `scikit-learn__scikit-learn-10297` emitted the **exact complete fix for `RidgeClassifierCV.__init__`** — failing ONLY because it dedented the 6-line method by a uniform `4` spaces!
   - Adding **deterministic uniform-indentation-shift matching** (requiring a unique exact dedented match, zero fuzzy heuristics) to `compile_search_replace_to_diff()` immediately compiled `sklearn-10297` cleanly and **passed `29 / 29` official SWE-bench Docker tests (`test_ridge_classifier_cv_store_cv_values`, exit code `0`, `RESOLVED_F2P = True`)!**
   - Consequently, BOTH `P1_baseline_raw_diff` (`rep=0`) and `P3_verbatim_search_replace` (`rep=0`, with uniform-indent compiler) advance to full 10-task Development and Validation evaluation.
