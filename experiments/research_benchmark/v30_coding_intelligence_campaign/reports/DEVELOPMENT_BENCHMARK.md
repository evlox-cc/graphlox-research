# GraphLox v3.0 — Development Benchmark (`v30_dev5` vs Frozen `v2.9`)

**Date**: 2026-12-28 | **Raw Data**: `development/v30_dev5_summary.json`, `development/v30_dev5_results.csv`, `development/v30_dev5/*.json`  
**Controlled Configuration**: Identical `5` Development tasks (`django-16256`, `matplotlib-24870`, `xarray-3993`, `pytest-8399`, `sklearn-10297`), identical `qwen2.5-coder:7b` (`Q4_K_M`, `temp=0`, `top_p=1`, `seed=42`, `num_ctx=4096`), identical repository snapshots and official SWE-bench Docker images. Zero held-out `test_patch` exposure during Steps 1–6.

---

## 1. Aggregate Head-to-Head Comparison (Dev `N = 5`)

| Metric | Frozen `v2.9` (Single-Shot `P3`) | **New `v3.0` (7-Step Closed-Loop)** | Delta |
|---|---:|---:|---:|
| Issue Analysis JSON Parse Rate | N/A | **100.0% (5/5)** | New capability |
| Exploration File Recall | **90.0%** | 70.0% | -20.0 pp (budget split) |
| Plan JSON Parse / Gold-File Recall | N/A | **100.0% / 60.0%** (`5/5` hit >=1 gold) | New capability |
| **Valid Patches** | 1 / 5 (20%) | **2 / 5 (40%)** | **+20 pp (2×)** |
| **Cleanly Applied Patches** | 1 / 5 (20%) | **2 / 5 (40%)** | **+20 pp (2×)** |
| **Existing Base-Repo Docker Tests Passed** | 0 / 5 (0%) | **2 / 5 (40% — 100% of applied!)** | **+40 pp** |
| **Official SWE-bench Docker Executed** | 1 / 5 (20%) | **2 / 5 (40%)** | **+20 pp (2×)** |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0.0 pp (No gain)** |
| Mean Model Calls / Task | 1.0 | 4.2 | +3.2 calls |
| Mean Retrieval Calls / Task | 1.0 | 2.0 | +1.0 call |
| Mean Total Prompt / Completion Tokens | 2,864 / 248 | 7,208 / 1,526 | `2.5×` prompt / `6.2×` compl |
| Mean Wall-Clock Latency / Task | 106.4 s | 386.3 s | `3.6×` slower |

---

## 2. Per-Task Development Outcomes (`v2.9` vs `v3.0`)

| Task ID | Frozen `v2.9` Outcome | `v3.0` Workflow Outcome | `v3.0` Attempts / Calls | Honest Diagnosis of `v3.0` Failure |
|---|---|---|---|---|
| `django__django-16256` | `compile_failure` (Edit #2 missed) | `no_applicable_patch` | 3 att / 5 calls | `7B` emitted `No-op edit (SEARCH == REPLACE)` on ALL 3 attempts under `~3.4K` prompt pressure |
| `matplotlib__matplotlib-24870` | `compile_failure` | **`test_failure` (APPLIED, 65/65 existing tests PASSED!)** | 1 att / 3 calls | Cleanly fixed `_tricontour.py`; missed 2nd file `contour.py` (`test_bool_autolevel` failed) |
| `pydata__xarray-3993` | `compile_failure` | `no_applicable_patch` | 3 att / 5 calls | Attempt 0 `No-op (SEARCH == REPLACE)`; Attempts 1–2 invented `def _integrate_one(self, coord, dim, **kwargs):` |
| `pytest-dev__pytest-8399` | `test_failure` (5 existing tests broken) | `no_applicable_patch` | 3 att / 5 calls | All 3 attempts copied ~60 lines into `<<<SEARCH` and truncated before `>>>END` (`num_predict=1024`) |
| `scikit-learn__scikit-learn-10297` | `compile_failure` | **`test_failure` (APPLIED, 28/28 existing tests PASSED!)** | 1 att / 3 calls | Edited docstring at `L1254` instead of `__init__` at `L1335`; passed existing tests so revision did not trigger |

## 3. Development Verdict

`v3.0` **doubled** clean patch application (`1/5 -> 2/5`) and achieved **`100%` (`2/2`) zero-regression pass rate on existing base-repo Docker tests**, while achieving `100%` structured issue analysis & plan compliance. However, **official `fail_to_pass` task resolution did NOT improve (`0/5` vs `0/5`)** at `3.6×` latency and `2.5×` prompt token cost. Frozen strictly unmodified (`integrity/frozen_v30_checksums.json`) and sent to unseen Validation (`v30_val5`) to test generalization honestly.
