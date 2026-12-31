# GraphLox v3.1 — Final Verification Report & Root-Cause Verdict

**Campaign:** `v31_model_context_campaign`  
**Date:** 2026-12-28  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Paid External API Spend:** \$0.00 (100% local `qwen2.5-coder:7b` `Q4_K_M`, zero model downloads, zero purchases).  
**Final Held-Out Dataset (`40` tasks):** Strictly preserved **UNTOUCHED**.

---

## 1. Integrity, Checksum & Test Verification

| Verification Check | Result | Evidence |
|---|---|---|
| Protected research checksums (ADCO v1.1/v1.2.1, Spec 37, manifests) | **11 / 11 OK** | `experiments/research_benchmark/environment/protected_checksums.json` |
| Frozen `v2.8` checksums | **3 / 3 OK** | `experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json` |
| Frozen `v28-CR` checksums | **6 / 6 OK** | `experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json` |
| Frozen `v2.9` checksums | **6 / 6 OK** | `experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json` |
| Frozen `v3.0` checksums | **9 / 9 OK** | `experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json` |
| Frozen `v3.1` checksums (locked before Validation) | **6 / 6 OK** | `experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json` |
| **Total Protected + Frozen Checksums** | **41 / 41 OK** | Zero protected or frozen files modified |
| Full Offline Unit Test Suite (`pytest tests/unit/`) | **239 / 239 PASSED** | Includes `2 / 2` new deterministic `v3.1` unit tests (`test_v31_context_investigation.py`) |
| Zero Held-Out `test_patch` Leakage | **Verified** | Step 5 `ValidationEngine` runs base-repo tests only; Step 7 runs official `test_patch` once after workflow exit |

---

## 2. Definitive Answer to the Research Question

> **Objective:** *Determine whether the main remaining bottleneck is model capability, context-window limitations, prompt construction, or their interaction — and whether `qwen2.5-coder:7b` can resolve SWE-bench tasks through improved context handling and workflow configuration.*

### Evidence-Backed Verdict: **Model Capability (`qwen2.5-coder:7b` `Q4_K_M`) IS the Primary Limiting Bottleneck**

We systematically isolated and eliminated every major context and workflow defect on Development (`N = 5`) and verified generalization on unseen Validation (`N = 5`):

1. **Context Window (`4096` vs `8192`):**
   - `num_ctx=8192` is hardware-feasible (`5.5 GB` RAM, `+0.4 GB` over `4096`) and prevents Ollama's verified silent leading-prompt truncation above `4,096` tokens.
   - However, **zero `v3.0` calls exceeded `4,096`**, and increasing `num_ctx` to `8192` lifted applied patches from `5/10` (`50%`) to `7/10` (`70%`) across Dev+Val while leaving official `fail_to_pass` resolution at **`0 / 10 (0%)`**.
2. **Context Ordering & Anti-Dilution (`v31_ordering`):**
   - Eliminating the `0.72/0.28` split and ordering context into 5 strict tiers (Target Function -> Class/Imports -> Dependencies -> Tests -> Docs/Headers) lifted Dev-5 exploration file recall from **`70% -> 90%` (+20 pp)** and eliminated line-number prefix echoing.
   - Yet when `RidgeClassifierCV.__init__` was placed at offset `0` instead of its docstring, Qwen 7B corrupted Python syntax on two consecutive attempts; official resolution remained **`0 / 5 (0%)`**.
3. **Multi-File Reasoning & Combined Configuration (`v31_combined`):**
   - Adding AST cross-file dependency & parallel-method mapping (`MultiFilePlanner`) + `num_ctx=8192` + 5-tier ordering achieved **`100.0%` gold-file recall (`9/9` gold files across Dev-5)**, **`90.0%` multi-file plan gold-file recall (`8/9` gold files)**, and the **first ever complete 2-file applied patch** (`matplotlib__matplotlib-24870`, `65/65` existing tests passed).
   - **Yet official `fail_to_pass` resolution remained `0 / 5 (0%)`** — Qwen 7B wrote semantically incorrect logic even on the 2-file `matplotlib-24870` patch (`self.zmax = 0.5; self.zmin = 0.5` instead of defaulting `levels = [0.5]`), emitted repeated `SEARCH == REPLACE` no-ops on `django-16256`, `xarray-3993`, and `pytest-8399` despite verbatim Tier 1 target functions at offset `0`, and degraded in patch application rate (`3/5 -> 1/5`) as prompt complexity increased.

---

## 3. Recommended Next Experiment (Model-Comparison Benchmark)

Because GraphLox `v3.1` (`FiveTierContextOrganizer` + `MultiFilePlanner`) now delivers **`100%` Dev gold-file recall** and **`90%` multi-file plan gold-file recall**, further local prompt engineering on `qwen2.5-coder:7b` (`Q4_K_M`) has reached diminishing returns (`0 / 30` official F2P across `v3.0` + `v3.1`).

**Recommended Next Step — Controlled Cross-Model Comparison on the Exact Frozen `v3.1` Pipeline:**
1. **Keep the frozen `v3.1` workflow (`v31_combined` at `num_ctx >= 8192`) and frozen `v3.0` baseline identical** — change ONLY the coding model.
2. **Arm A (Local Control):** `qwen2.5-coder:7b` (`Q4_K_M`, already measured: `0 / 5` Dev, `0 / 5` Val).
3. **Arm B (Frontier Coding Model, once OpenRouter credits are funded):** `anthropic/claude-sonnet-5.6` or `deepseek/deepseek-v3.2` on the exact same 5 Dev + 5 Val tasks (budget-capped via existing `SpendingGuard`, `allow_fallbacks=False`) to measure whether GraphLox `v3.1`'s **100% file recall / 90% multi-file plan recall / 5-tier context ordering** converts directly into verified SWE-bench `fail_to_pass` resolutions once the 7B model ceiling is removed.
4. **Preserve the 40-task Held-Out dataset untouched** until a candidate demonstrates positive official `fail_to_pass` resolution on both Dev and Validation.

---

## 4. Complete Artifact Manifest (`experiments/research_benchmark/v31_model_context_campaign/`)

1. `MODEL_CAPABILITY_FORENSIC_AUDIT.md`
2. `CONTEXT_WINDOW_INVESTIGATION.md`
3. `CONTEXT_ORDERING_EXPERIMENT.md`
4. `MULTI_FILE_REASONING_ANALYSIS.md`
5. `DEVELOPMENT_BENCHMARK.md`
6. `VALIDATION_BENCHMARK.md`
7. `FINAL_VERIFICATION_REPORT.md`
8. `run_v31_benchmark.py`
9. `integrity/frozen_v31_checksums.json`
10. `development/v30_ctx8192_dev5_summary.json`, `development/v31_ordering_dev5_summary.json`, `development/v31_combined_dev5_summary.json`
11. `validation/v30_ctx8192_val5_summary.json`
