# GraphLox — Coding Reliability Unseen Validation Gate Report (`N = 5` Multi-Repo Tasks)

**Date**: 2026-12-28 | **Raw Data**: `validation/val5_gate_results.csv`, `validation/val5_gate_summary.json`, `validation/val5_gate/*.json`  
**Strict Split Discipline**: Evaluated **once** on `5` deterministic unseen Validation tasks across `5` distinct repositories (`astropy__astropy-8707`, `django__django-13512`, `matplotlib__matplotlib-25479`, `psf__requests-1766`, `pydata__xarray-3095`), completely disjoint from Development and Final Held-Out. Zero tuning performed on Validation.

---

## 1. Validation Gate Comparison (`qwen2.5-coder:7b`, `2,000` Tokens, Official SWE-bench Docker)

| Arm | Tasks | File Recall | Valid Diffs | Cleanly Applied | Official Docker Runs | Official `fail_to_pass` Resolved | Mean Prompt / Compl Tokens | Mean Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `D_graphlox_v28 + P1` *(Frozen Baseline)* | 5 | **40.0%** | 4/5 | 1/5 (20%) | 1/5 | 0/5 | 2,861 / 198 | **88.6 s** |
| `E_coding_reliability + P1` *(Context Only)* | 5 | 30.0% | 4/5 | 0/5 (0%) | 0/5 | 0/5 | 2,783 / 245 | 95.3 s |
| **`E_coding_reliability + P3` *(Context + Verbatim S/R)*** | **5** | 30.0% | 2/5 | **2/5 (40%)** | **2/5 (40%)** | 0/5 | 2,904 / 346 | 118.6 s |

---

## 2. Per-Task Validation Breakdown (`5` Unseen Repositories)

| Task ID | Repo | Frozen `v2.8 + P1` | `v28-CR + P1` | `v28-CR + P3` (Verbatim S/R) |
|---|---|---|---|---|
| `astropy__astropy-8707` | `astropy` | `patch_application_failure` | `patch_application_failure` | `validation_or_compile_failure` |
| `django__django-13512` | `django` | `patch_application_failure` | `patch_application_failure` | **`test_failure` (APPLIED + Official Docker Run!)** |
| `matplotlib__matplotlib-25479` | `matplotlib` | **`test_failure` (APPLIED + Docker Run!)** | `validation_or_compile_failure` | `validation_or_compile_failure` |
| `psf__requests-1766` | `requests` | `patch_application_failure` | `patch_application_failure` | **`test_failure` (APPLIED + Official Docker Run!)** |
| `pydata__xarray-3095` | `xarray` | `validation_or_compile_failure` | `patch_application_failure` | `validation_or_compile_failure` |

---

## 3. Honest Validation Assessment & Freeze Selection Decision

1. **Patch Application Generalization Confirmed**: Across **both** Development (`4/10` vs `0/10`) and unseen Validation (`2/5` vs `1/5`), **`v28-coding-reliability-candidate-01 + P3_verbatim_search_replace`** achieved **`6 / 15` (`40.0%`) cleanly applied & official-Docker-executed patches** vs Frozen `v2.8 + P1`'s **`1 / 15` (`6.7%`)** — a **`6×` improvement in end-to-end patch application reliability**!
2. **Honest Trade-Off Exposed by Validation (File Diversity vs Complete-Function Depth at 2K)**:
   - Raising `per_file_cap` to `0.68` at `2,000` tokens boosted exact gold-symbol source-line coverage (`1.76×` on Dev), but reduced 2K file recall on these 5 unseen Validation tasks (`30.0%` vs Frozen `v2.8`'s `40.0%`) and caused `E_coding_reliability + P1` to apply `0/5` vs `1/5` on Frozen `v2.8 + P1`.
   - Meanwhile, `0 / 5` tasks reached official `fail_to_pass` resolution on Validation across ALL three arms under `qwen2.5-coder:7b` (`Q4_K_M`), showing that once patches cleanly apply (`django-13512`, `requests-1766`, `matplotlib-25479`), **7B model reasoning (`RC-CODE-04`)** remains the active bottleneck!
3. **Freeze Decision**: Selected `v28-coding-reliability-candidate-01 + P3_verbatim_search_replace (rep=0)` as the best candidate based on combined Dev + Validation (`6/15` applied & Docker-tested, `1/15` official F2P resolution vs `1/15` applied, `0/15` resolved for Frozen v2.8 + P1), froze all 6 candidate source/test SHA-256 checksums (`integrity/frozen_cr_checksums.json`), and advanced strictly unmodified to the single-shot **Final Held-Out Evaluation (`heldout5_final`)**.
