# GraphLox — Coding Reliability Locked Final Held-Out Report

**Date**: 2026-12-28 | **Raw Data**: `final_heldout/heldout5_final_results.csv`, `final_heldout/heldout5_final_summary.json`, `forensics/all80_retrieval_and_linecov.json`  
**Frozen Candidate SHA-256 Lock**: `integrity/frozen_cr_checksums.json` (locked prior to Held-Out execution; zero post-hoc edits)

---

## 1. Locked Held-Out Coding Evaluation (`N = 5` Unseen Tasks × `2` Arms = `10` Runs)

Evaluated **once** on `5` deterministic unseen Final Held-Out tasks (`astropy__astropy-14369`, `django__django-14315`, `django__django-14631`, `matplotlib__matplotlib-14623`, `matplotlib__matplotlib-25775`) using `qwen2.5-coder:7b` (`Q4_K_M`, `2,000`-token budget) and official SWE-bench Docker images with official held-out `test_patch` diffs:

| Arm | Tasks | File Recall | Valid Diffs | Cleanly Applied | Official Docker Runs | Official `fail_to_pass` Resolved | Mean Prompt / Compl Tokens | Mean Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`D_graphlox_v28 + P1` *(Frozen v2.8 Baseline)*** | 5 | 53.3% | **5/5** | **3/5 (60%)** | **3/5 (60%)** | **0/5 (0%)** | 2,715 / 333 | 110.0 s |
| **`E_coding_reliability + P3` *(Frozen CR Candidate)*** | 5 | 53.3% | 1/5 | 1/5 (20%) | 1/5 (20%) | **0/5 (0%)** | 2,763 / 368 | 116.7 s |

### Per-Task Held-Out Outcomes

| Task ID | Repo | Frozen `v2.8 + P1` | Frozen `v28-CR + P3` |
|---|---|---|---|
| `astropy__astropy-14369` | `astropy` | `patch_application_failure` | `validation_or_compile_failure` |
| `django__django-14315` | `django` | `test_failure` (APPLIED + Docker run) | `test_failure` (APPLIED + Docker run) |
| `django__django-14631` | `django` | `test_failure` (APPLIED + Docker run) | `validation_or_compile_failure` |
| `matplotlib__matplotlib-14623` | `matplotlib` | `test_failure` (APPLIED + Docker run) | `validation_or_compile_failure` |
| `matplotlib__matplotlib-25775` | `matplotlib` | `patch_application_failure` | `validation_or_compile_failure` |

---

## 2. Full `N = 40` Locked Held-Out Offline Context Coverage (`all80_retrieval_and_linecov.json`)

| Budget | Metric | Frozen `v2.8` (`N = 40`) | Frozen `v28-CR` (`N = 40`) | Delta |
|---:|---|---:|---:|---:|
| **2,000** | File Recall | 42.53% | **43.87%** | **+1.34 pp** |
| **2,000** | Gold-Symbol Source-Line Coverage | 14.50% | **15.39%** | **+0.89 pp** |
| **2,000** | Irrelevant Context Ratio | 65.49% | **60.24%** | **-5.25 pp** |
| **4,000** | File Recall | **56.37%** | 46.99% | **-9.38 pp (regression)** |
| **4,000** | Gold-Symbol Source-Line Coverage | **28.07%** | 24.92% | -3.15 pp |
| **4,000** | Irrelevant Context Ratio | **67.01%** | 68.15% | +1.14 pp |

---

## 3. Honest Held-Out Verdict

1. **No Official Held-Out Resolution Gain**: Both `Frozen v2.8 + P1` and `Frozen v28-CR + P3` achieved **`0 / 5` official `fail_to_pass` resolutions** on Held-Out under `qwen2.5-coder:7b` (`Q4_K_M`).
2. **Held-Out Patch Application Reversed**: Although `v28-CR + P3` outperformed Frozen `v2.8 + P1` across Dev (`4/10` vs `0/10`) and Validation (`2/5` vs `1/5`), on Held-Out `Frozen v2.8 + P1` applied **`3/5`** vs **`1/5`** for `v28-CR + P3` (and **all 4 applied Held-Out patches failed official `fail_to_pass` tests**).
3. **4K Packing Trade-Off Confirmed**: On all `N = 40` Held-Out tasks (and all `N = 80` tasks), `v28-CR` improved **all 3 metrics at 2K** (`FileRec`, `GoldSymLineCov`, `Irrel`), whereas raising `per_file_cap` to `0.48` at **4K** caused a `-7.9 pp` overall (`-9.4 pp` Held-Out) file-recall regression vs Frozen `v2.8`'s `0.38` cap.
4. Per strict research integrity, **no post-hoc edits were made after observing Held-Out results**.
