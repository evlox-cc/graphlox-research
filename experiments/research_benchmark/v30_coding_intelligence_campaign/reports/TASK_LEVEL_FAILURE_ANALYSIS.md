# GraphLox v3.0 — Task-Level Failure Analysis (`10` Tasks: Dev `5` + Validation `5`)

**Date**: 2026-12-28 | **Raw Evidence**: `development/v30_dev5/*.json`, `validation/v30_val5/*.json`

---

## Complete Task-Level Classification Across All 10 Evaluated v3.0 Tasks

| Split | Task ID | Issue OK? | FRec | PlanRec | Attempts | Applied? | Existing Tests Passed? | Official F2P? | Primary Failure Category | Verified Exact Root Cause |
|---|---|---|---:|---:|---:|---|---|---|---|---|
| Dev | `django-16256` | Yes | 0.50 | 0.50 | 3 | No | No | No | **6. Incorrect code generation (No-op)** | `7B` emitted `SEARCH == REPLACE` no-op on ALL 3 attempts under `~3.4K` prompt length (`num_ctx=4096`) |
| Dev | `matplotlib-24870` | Yes | 0.50 | 0.50 | 1 | **Yes** | **Yes (65/65)** | No | **5. Incomplete implementation + 3. Missing 2nd file** | Fixed `_tricontour.py` cleanly; budget-split exploration dropped `contour.py` so `test_bool_autolevel` failed |
| Dev | `xarray-3993` | Yes | 1.00 | 0.50 | 3 | No | No | No | **4. Incorrect plan + 7. Patch failure** | Planned `_integrate_one` instead of `DataArray.integrate`; Att 0 no-op, Att 1–2 invented wrong method signature |
| Dev | `pytest-8399` | Yes | 0.50 | 0.50 | 3 | No | No | No | **7. Patch failure (Truncation)** | Copied ~60-line function into `<<<SEARCH`, truncating before `>>>END` (`num_predict=1024`) on all 3 attempts |
| Dev | `sklearn-10297` | Yes | 1.00 | 1.00 | 1 | **Yes** | **Yes (28/28)** | No | **6. Incorrect code generation (Docstring edit)** | Edited docstring (`L1254`) instead of auto-expanded `__init__` (`L1335`) appended near `4096`-token context limit; existing tests passed so no revision triggered |
| Val | `astropy-8707` | Yes | 0.50 | 0.50 | 3 | **Yes** | No | No | **6. Incorrect code generation (SyntaxError)** | Grounded Revision 1 recovered anchor to `app=1`, but introduced `SyntaxError: unexpected indent` at L352; Revision 2 missed anchor |
| Val | `django-13512` | Yes | 0.50 | 0.00 | 1 | **Yes** | **Yes (34/34)** | No | **4. Incorrect plan** | Explored `forms/fields.py` (`FRec=0.50`) yet planned & edited `db/models/fields/json.py` instead |
| Val | `matplotlib-25479` | Yes | 0.00 | 0.00 | 3 | No | No | No | **2. Incorrect file localization** | Exploration missed gold file (`FRec=0.00`); Att 0 anchor miss, Att 1 no-op, Att 2 truncated |
| Val | `requests-1766` | Yes | 1.00 | 1.00 | 3 | No | No | No | **7. Patch failure (Repeated anchor miss)** | Hit exact file & plan (`1.00`), yet `7B` repeated the identical non-matching `def build_digest_header` anchor across all 3 attempts |
| Val | `xarray-3095` | Yes | 0.50 | 0.50 | 3 | **Yes** | No | No | **6. Incorrect code generation (SyntaxError)** | Grounded Revision 1 recovered truncated Att 0 to `app=1`, but introduced `SyntaxError` at L1952; Revision 2 emitted no-op |

## Key Distribution Insight (`N = 10` Tasks)

- **Issue Understanding Failures**: **`0 / 10` (`0%`)** — Step 1 succeeded on every task!
- **Localization Misses (`FRec = 0.00`)**: **`1 / 10` (`10%`)** (`matplotlib-25479`).
- **7B Code-Generation / Syntax / No-Op / Truncation Failures (even with right file & grounded disk lines)**: **`7 / 10` (`70%`)** (`django-16256`, `xarray-3993`, `pytest-8399`, `sklearn-10297`, `astropy-8707`, `requests-1766`, `xarray-3095`).
- **Single-File Plan Bias / Missing 2nd File**: **`2 / 10` (`20%`)** (`matplotlib-24870`, `django-13512`).
