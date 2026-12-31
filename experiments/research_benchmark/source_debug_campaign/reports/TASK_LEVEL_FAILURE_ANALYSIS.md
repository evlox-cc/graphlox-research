# GraphLox — Task-Level Failure Analysis (Applied-But-Failed & `v29` Official Docker Runs)

**Date**: 2026-12-28 | **Raw Evidence**: `development/v29_dev5/*.json`, `validation/v29_val5/*.json`, `final_heldout/v29_heldout5/*.json`, `coding_reliability_campaign/`

---

## 1. Forensic Analysis of Every Applied-But-Failed Task (Phase 3C)

Rather than blaming `qwen2.5-coder:7b` automatically, we inspected the **exact patch generated**, the **exact official SWE-bench Docker test failure**, and **whether all required files/lines were present in context**:

| Task ID | Split | Arm | File Recall | Official Docker Result | Exact Patch Behavior vs Task Requirement | True Root Cause |
|---|---|---|---:|---|---|---|
| `matplotlib__matplotlib-24870` | Dev | `v28-CR:P3` | 0.50 | **65 passed, 1 failed** (`test_bool_autolevel`) | Patched `tri/_tricontour.py` cleanly; missed `lib/matplotlib/contour.py` (which tests `contour()` directly) | **Context (`RC-CODE-02`)**: `per_file_cap=0.68` starved 2nd gold file `contour.py` (`v29` fixed recall to `1.00`!) |
| `scikit-learn__scikit-learn-10297` | Dev | `v28-CR:P1` vs `P3` | 1.00 | `P1`: **28/29** (`test_ridge_classifier_cv_store_cv_values` failed) / `P3`: **29/29 PASSED!** | `P1` passed `store_cv_values=False` to `super().__init__` without adding param to `def __init__`; `P3` added both and **RESOLVED**! | **Model slip in P1 (`RC-CODE-04`)**; resolved under `P3` with AST class drill-down |
| `pydata__xarray-3993` | Dev | `v28-CR:P1` | 1.00 | **2,432 passed, 19 failed** | Both gold files (`dataarray.py`, `dataset.py`) present; model edited wrong condition in `_integrate_one` instead of renaming `dim` -> `coord` in `DataArray.integrate` | **Model Reasoning (`RC-CODE-04`)** |
| `pytest-dev__pytest-8399` | Dev | `v28-CR:P3` & `v29:P3` | 0.50–1.00 | **55 passed, 5 failed** | Model renamed `setUpClass` -> `_setUpClass` (breaking `unittest.TestCase` method lookup!) instead of prefixing the pytest fixture name with `_unittest_setUpClass_fixture` | **Model Reasoning (`RC-CODE-04`)** |
| `psf__requests-1921` | Dev | `v28-CR:P3` | 0.00 | **115 passed, 4 failed** | Missed gold file `requests/sessions.py`; edited vendored `urllib3/util.py` | **Retrieval (`RC-CODE-01`)** |
| `django__django-13512` | Val | `v28-CR:P3` | 0.00 | **34 passed, 1 failed** | Missed gold file `django/forms/fields.py` (`JSONField.prepare_value`); edited `db/models/fields/json.py` instead (`v29` recovered `FRec = 0.50`!) | **Retrieval (`RC-CODE-01`)** |
| `psf__requests-1766` | Val | `v28-CR:P3` & `v29:P3` | 1.00 | Official F2P failed | Model received `requests/auth.py` (`FRec=1.00`) yet generated incomplete `qop="auth"` quoting logic | **Model Reasoning (`RC-CODE-04`)** |
| `pydata__xarray-3095` | Val | `v29:P3` | 0.50 | Official F2P failed | Applied cleanly to `xarray/core/variable.py` (`copy(deep=True)` on `IndexVariable`), failed edge case in Unicode dtype casting | **Model Reasoning (`RC-CODE-04`)** |
| `django__django-14315` | Held-Out | `v2.8:P1`, `v28-CR:P3`, `v29:P3` | 1.00 | **2 passed, 1 failed, 9 errors** | Model received `postgresql/client.py` (`FRec=1.00`), returned `env={}` instead of `env=None` when empty | **Model Reasoning (`RC-CODE-04`)** |
| `django__django-14631` | Held-Out | `v2.8:P1` | 0.50 | **117 passed, 3 failed** (`test_filefield_initial_callable`) | Edited `django/forms/forms.py` cleanly; missed 2nd gold file `django/forms/boundfield.py` | **Retrieval (`RC-CODE-01`) + Multi-File Reasoning** |
| `matplotlib__matplotlib-14623` | Held-Out | `v2.8:P1` & `v29:P3` | 0.33 | Official F2P failed | Edited `axes/_base.py:set_yscale`; missed `axis.py` & `scale.py` (`FRec=0.33`) and injected wrong `set_inverted(True)` call | **Retrieval (`RC-CODE-01`) + Model Reasoning (`RC-CODE-04`)** |

---

## 2. Quantitative Attribution Across All 11 Applied-But-Failed Tasks

- **Pure Retrieval / Context Miss (`FRec < 1.0` where missing file was required)**: `5 / 11` (`45.5%`) — `matplotlib-24870`, `requests-1921`, `django-13512`, `django-14631`, `matplotlib-14623`.
- **Pure 7B Model Reasoning Error (even with `FRec = 1.00` or exact target function present)**: `6 / 11` (`54.5%`) — `xarray-3993`, `pytest-8399`, `sklearn-10297` (`P1`), `requests-1766`, `xarray-3095`, `django-14315`.
- **Harness / Environment Failures**: **`0 / 11` (`0.0%`)** — every single Docker test run executed cleanly and reported authentic `fail_to_pass` / `pass_to_pass` outcomes.
