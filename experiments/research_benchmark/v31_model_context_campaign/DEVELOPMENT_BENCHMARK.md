# GraphLox v3.1 — Controlled Development Benchmark (Phase 6)

**Campaign:** `v31_model_context_campaign`  
**Date:** 2026-12-28  
**Dataset:** 5 Frozen Development SWE-bench Verified tasks (`django__django-16256`, `matplotlib__matplotlib-24870`, `pydata__xarray-3993`, `pytest-dev__pytest-8399`, `scikit-learn__scikit-learn-10297`; 4 of 5 are multi-file tasks).  
**Model & Settings:** Identical `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`), `temperature=0.0`, `top_p=1.0`, `seed=42`, `max_revisions=2`, official SWE-bench Docker images (`test_patch` applied ONLY in Step 7).

---

## 1. Four-Arm Controlled Comparison on Development (`N = 5`)

| Metric | 1. Frozen `v3.0` (`4096`) | 2. `v3.0` + `8192` | 3. `v3.1` 5-Tier (`4096`) | 4. `v3.1` Combined (`8192` + 5-Tier + Multi-File) |
|---|---:|---:|---:|---:|
| Runtime `num_ctx` | 4,096 | 8,192 | 4,096 | 8,192 |
| Context Ordering | `v3.0` append | `v3.0` append | **5-Tier + Anti-Dilution** | **5-Tier + Anti-Dilution** |
| Planning Mode | Single-schema | Single-schema | Single-schema | **Cross-File + Completeness** |
| Issue Analysis JSON Valid | 5 / 5 (100%) | 5 / 5 (100%) | 5 / 5 (100%) | 5 / 5 (100%) |
| Plan JSON Valid | 5 / 5 (100%) | 5 / 5 (100%) | 5 / 5 (100%) | 5 / 5 (100%) |
| **Exploration File Recall** | 70.0% | 70.0% | 90.0% (+20 pp) | **100.0% (+30 pp)** |
| **Plan Gold-File Recall** | 60.0% | 60.0% | 60.0% | **90.0% (+30 pp)** |
| Mean Verified Planned Files | 1.00 | 1.00 | 1.00 | 2.20 |
| **Valid Patches** | 2 / 5 (40%) | **3 / 5 (60%)** | 2 / 5 (40%) | 1 / 5 (20%) |
| **Applied Patches** | 2 / 5 (40%) | **3 / 5 (60%)** | 2 / 5 (40%) | 1 / 5 (20%) |
| **Existing Base Tests Passed** | **2 / 5 (40%)** | **2 / 5 (40%)** | 1 / 5 (20%) | 1 / 5 (20%) |
| Official Docker Executed | 2 / 5 (40%) | **3 / 5 (60%)** | 2 / 5 (40%) | 1 / 5 (20%) |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0 / 5 (0%)** |
| Mean Patch Gold-File Coverage | 0.30 | **0.40** | 0.30 | 0.20 |
| Multi-File Complete Patches (of 4) | 0 / 4 (0%) | 0 / 4 (0%) | 0 / 4 (0%) | **1 / 4 (25%)** |
| Mean Model Calls / Task | 4.20 | 4.20 | 4.60 | 4.60 |
| Mean Prompt Tokens / Task | 7,208.0 | 7,309.0 | 7,524.0 | 9,702.2 |
| Mean Completion Tokens / Task | 1,526.0 | 1,741.6 | 1,860.0 | 2,429.6 |
| Mean Wall Latency / Task | **386.3 s** | 436.0 s | 434.0 s | 595.4 s |
| Loaded Ollama Size (`ollama ps`) | 5.1 GB | 5.5 GB | 5.1 GB | 5.5 GB |
| Peak Ollama RSS | — | 5,356.7 MB | 5,796.4 MB | 6,541.4 MB |

---

## 2. Per-Task Breakdown Across All 4 Development Arms

| Task ID | 1. `v3.0` (`4096`) | 2. `v3.0 + 8192` | 3. `v3.1` 5-Tier (`4096`) | 4. `v3.1` Combined (`8192`) |
|---|---|---|---|---|
| `django__django-16256` | FRec 0.50, no-op (app=0) | FRec 0.50, no-op (app=0) | FRec 0.50, no-op (app=0) | **FRec 1.00**, no-op (app=0) |
| `matplotlib__matplotlib-24870` | FRec 0.50, 1f app, exPass=1, F2P=0 | FRec 0.50, 1f app, exPass=1, F2P=0 | **FRec 1.00**, 1f app, exPass=1, F2P=0 | **FRec 1.00, Plan 1.00, 2f app (PatchCov 1.00), exPass=1**, F2P=0 |
| `pydata__xarray-3993` | FRec 1.00, no-op (app=0) | FRec 1.00, **1f app**, exPass=0, F2P=0 | FRec 1.00, no-op (app=0) | **FRec 1.00, Plan 1.00**, no-op (app=0) |
| `pytest-dev__pytest-8399` | FRec 0.50, trunc (app=0) | FRec 0.50, trunc (app=0) | **FRec 1.00**, anchor/no-op (app=0) | **FRec 1.00, Plan 1.00**, anchor/no-op (app=0) |
| `scikit-learn__scikit-learn-10297` | FRec 1.00, 1f app (doc), exPass=1, F2P=0 | FRec 1.00, 1f app (doc), exPass=1, F2P=0 | FRec 1.00, 1f app (SyntaxErr), exPass=0, F2P=0 | FRec 1.00, over-planned 3f, anchor miss (app=0) |

---

## 3. Development Selection Decision for Phase 7 Validation

Because **all four arms achieved `0 / 5` official `fail_to_pass` resolution**, we select the Validation candidate strictly by the highest Development coding-execution metrics (`applied_patches`, `existing_tests_passed`, and `mean_patch_gold_file_coverage`) without tuning on Validation:

- **Selected Development Winner for Phase 7 Validation:** **`v3.0 + 8192` (`v30_ctx8192`)** — highest Development applied-patch rate (**`3 / 5 [60%]`** vs `2/5` and `1/5`), tied-highest existing base-test pass rate (**`2 / 5 [40%]`**), highest mean patch gold-file coverage (**`0.40`**), and `5.5 GB` memory footprint.
- **Why `v3.1 Combined` was NOT selected as the coding winner on Qwen 7B:** Although `v3.1 Combined` achieved far superior retrieval (**`100%` file recall**), planning (**`90%` plan gold-file recall**), and multi-file completeness (**`1/4`**), asking `qwen2.5-coder:7b` to synthesize multi-file patches over `9.7K` tokens degraded its patch application rate (`1/5 = 20%`) and raised latency to `595 s`. Those retrieval/planning modules (`FiveTierContextOrganizer`, `MultiFilePlanner`) are preserved and frozen in `src/graphlox/product/v31_context_investigation/` for evaluation with a stronger coding model.

---

## 4. Raw Artifact Locations

- `experiments/research_benchmark/v31_model_context_campaign/development/v30_ctx8192_dev5_summary.json`
- `experiments/research_benchmark/v31_model_context_campaign/development/v31_ordering_dev5_summary.json`
- `experiments/research_benchmark/v31_model_context_campaign/development/v31_combined_dev5_summary.json`
