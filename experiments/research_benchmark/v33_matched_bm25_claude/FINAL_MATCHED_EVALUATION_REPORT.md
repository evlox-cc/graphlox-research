# Final Matched Evaluation Report — BM25 vs Frozen GraphLox `v3.3.0-rc1` (`claude-sonnet-5-6`)

**Experiment Directory:** `experiments/research_benchmark/v33_matched_bm25_claude/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Final Research Verdict:** **`PROMISING`**

---

## A. Executive Summary

- **What was compared:** Controlled matched evaluation of **System A (`bm25`, pure lexical baseline)** vs **System B (`graphlox_v33`, frozen `v3.3.0-rc1`)**, sharing identical `claude-sonnet-5-6` model config, shared Step 1 `IssueAnalysis`, identical `StructuredMultiFilePlannerV33`, `AdaptiveContextOrganizerV33` (`Step 2 <= 2,600`, `Step 3 <= 3,700`), frozen `_V31_IMPLEMENT_SYSTEM` prompt, `AtomicPatchSafetyPipelineV33(PRODUCTION_ONLY_REJECT)`, `ValidationEngine`, and `run_swebench_docker_eval_v33`.
- **Completed evaluations:** **20 / 20** (`5 Development + 5 unseen Validation` × `2` arms).
- **Model verified on all 72 / 72 API calls:** `claude-sonnet-5-6` (`thinking={"type":"adaptive"}`, `output_config={"effort":"low"}`, `+2048` headroom, **0 errors, 0 fallbacks**).
- **Total expenditure:** **\$1.761942 USD** (**\$0.7381** below the \$2.50 hard cap; below the ~\$1.90 target).
- **Main finding:** **GraphLox `v3.3.0-rc1` resolved `9 / 10 (90%)` tasks vs BM25's `6 / 10 (60%)` (`+3` tasks; Dev `5/5` vs `3/5`, unseen Val `4/5` vs `3/5`) at virtually identical arm API spend (`\$0.8463` vs `\$0.8423`), cutting cost per resolved task by `−33.0%` (`\$0.1404 → \$0.0940`).** Every one of the 3 wins (`django-16256`, `matplotlib-24870`, `django-13512`) traced directly to a missing gold file in `bm25` that `graphlox_v33` delivered.

---

## B. Retrieval Comparison (Pre-Generated Matched Contexts, `RAW_RETRIEVAL_RESULTS.json`)

| Split | Arm | MRR | Step 2 & Final `FRec` | `Sym` | `GLine` | `RelTok` | `Irrel` | `Dup` | Mean `CtxTok` (`/3700`) | `DropProd` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **DEV** (`N=5`) | `bm25` | 0.600 | 60.0% | 54.0% | **48.3%** | **1,795** | **25.6%** | 13.8% | 1,979 | 0 |
| | **`graphlox_v33`** | **0.867** | **100.0%** | **75.0%** | 28.4% | 1,573 | 50.0% | **12.3%** | 3,232 | 0 |
| **VAL** (`N=5`) | `bm25` | 0.400 | 40.0% | 67.5% | 25.4% | 777 | 74.0% | 18.5% | 2,605 | 0 |
| | **`graphlox_v33`** | **0.590** | **70.0%** | **80.0%** | **49.6%** | **840** | **69.2%** | **8.6%** | 2,562 | 0 |

---

## C. Coding Comparison (Live `claude-sonnet-5-6` + Official Docker SWE-bench Evaluator)

| Split | Arm | Live `FRec` | Valid Diff | Applied | `MF` Comp (`4` tasks) | ExTest Pass | Docker Exec | **Official `RESOLVED`** | `INCONCLUSIVE` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **DEV** (`N=5`) | `bm25` | 80.0% | 4 / 5 | 4 / 5 | 1 / 4 (25%) | 2 / 5 | 4 / 5 | **3 / 5 (60%)** | 0 / 5 |
| | **`graphlox_v33`** | **100.0%** | **5 / 5** | **5 / 5** | **4 / 4 (100%)** | **3 / 5** | **5 / 5** | **5 / 5 (100%)** | 0 / 5 |
| **VAL** (`N=5`) | `bm25` | 70.0% | 5 / 5 | 5 / 5 | 1 / 4 (25%) | 2 / 5 | 5 / 5 | **3 / 5 (60%)** | 1 / 5* |
| | **`graphlox_v33`** | **80.0%** | 5 / 5 | 5 / 5 | **2 / 4 (50%)** | 2 / 5 | 5 / 5 | **4 / 5 (80%)** | 0 / 5 |
| **TOTAL** (`N=10`) | `bm25` | 75.0% | 9 / 10 | 9 / 10 | 2 / 8 (25%) | 4 / 10 | 9 / 10 | **6 / 10 (60%)** | 1 / 10* |
| | **`graphlox_v33`** | **90.0%** | **10 / 10** | **10 / 10** | **6 / 8 (75%)** | **5 / 10** | **10 / 10** | **9 / 10 (90%)** | 0 / 10 |

*\*Raw Docker log confirms `django__django-13512` (`bm25`) failed `test_json_display_for_field` with `AssertionError` (`FAILED (failures=1)`); evaluator conservatively returned `INCONCLUSIVE` due to Django's concatenated subTest line (`BUG-V33-11`).*

---

## D. Task-by-Task Analysis

- **3 Direct Causal `GraphLox v3.3` Wins:**
  1. `django__django-16256` (Dev): `bm25` missed `contenttypes/fields.py` (`6/9` F2P, `UNRESOLVED`) vs `v3.3` delivered both (`9/9` F2P, `RESOLVED`).
  2. `matplotlib__matplotlib-24870` (Dev): `bm25` delivered only `283` tok of imports + tutorial (model refused to edit, `UNRESOLVED`) vs `v3.3` delivered both gold files (1-shot `RESOLVED`, `\$0.0720`).
  3. `django__django-13512` (unseen Val): `bm25` missed `admin/utils.py` (`AssertionError`, `INCONCLUSIVE`*) vs `v3.3` recovered `admin/utils.py` via AST `__init__.py` re-export provenance using 538 fewer tokens (1-shot `RESOLVED`, `35/35 OK`).
- **6 Shared Resolutions:** `pydata__xarray-3993` (note: `v3.3` patched **both** gold files while `bm25` patched only `dataarray.py`), `pytest-dev__pytest-8399`, `scikit-learn__scikit-learn-10297`, `astropy__astropy-8707`, `psf__requests-1766`, `pydata__xarray-3095`.
- **1 Shared Unresolved Task:** `matplotlib__matplotlib-25479` (unseen Val) — both arms delivered `cm.py` only and omitted companion `colors.py` (`Colormap.__copy__`), producing identical failing patches (`1` regression).

---

## E. Cost Comparison

- **Total Campaign Spend:** **\$1.761942 USD** (`\$0.073400` shared Step 1 + `\$0.842252` `bm25` + `\$0.846290` `graphlox_v33`).
- **Cost per Resolved Task (arm-only):** `bm25` **\$0.1404** vs `graphlox_v33` **\$0.0940 (−33.0%)**.
- **Retrieval latency overhead:** `+259 ms` (Dev) / `+344 ms` (Val) vs `~80–90 s` total wall time.

---

## F. Validation Generalization

Development advantages retained on **unseen Validation** at nearly identical context size (`2,829` vs `2,793` tokens, `+1.3%`): `MRR 0.400 → 0.590`, `Final FRec 40% → 70%` (pre-gen) / `70% → 80%` (live), `GLine 25.4% → 49.6%`, `MF Comp 1/4 → 2/4`, and **`RESOLVED 3/5 → 4/5`**. The `django__django-13512` AST re-export win is a particularly clean demonstration of structural graph advantage generalizing to unseen code.

---

## G. Limitations

1. **Small sample (`N = 10` pairs: `5` Dev, `5` Val):** **No statistical significance is claimed.**
2. **Single model (`claude-sonnet-5-6`) & Development overlap:** 5 of 10 tasks were used in earlier engineering cycles; treat Validation (`4/5` vs `3/5`) as the cleaner generalization signal.
3. **Live context token difference on Dev (`3,155` vs `2,091`):** Both arms respected the exact `3,700` cap, and Val was nearly identical (`2,829` vs `2,793`), but Dev's higher `v3.3` fill reflects richer companion packing.
4. **Planner provenance input:** `StructuredMultiFilePlannerV33` received AST provenance links from `graphlox_v33` (and `[]` from `bm25`).
5. **Known open items:** `matplotlib-25479` (`colors.py` missed at packing boundary), Django concatenated subTest line parsing (`BUG-V33-11`).
6. **Held-Out set untouched:** Generalization to the 40-task Held-Out set has **not** yet been measured and requires separate user authorization.

---

## H. Final Research Verdict: **`PROMISING`**

GraphLox `v3.3.0-rc1` demonstrates encouraging, mechanistically traceable retrieval, multi-file completeness, and official coding-resolution improvements over pure BM25 under matched Claude Sonnet 5.6 conditions (`9/10` vs `6/10` resolved; `5/5` vs `3/5` Dev; `4/5` vs `3/5` Val) at identical total API cost (`\$0.8463` vs `\$0.8423`) and `−33.0%` lower cost per resolved task, with clear, honest limitations (`N = 10`, single model, `matplotlib-25479` companion miss).

**Post-run integrity verified:** `41/41` protected checksums, `9/9` `v3.3` manifest, `10/10` locked `v3.2` snapshot, `0` secret leaks, Held-Out untouched. **Stopping here per instructions — no further experiments, optimization cycles, or paid API calls initiated.**
