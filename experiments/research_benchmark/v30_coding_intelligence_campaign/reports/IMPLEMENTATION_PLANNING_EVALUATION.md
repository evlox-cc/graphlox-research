# GraphLox v3.0 — Step 3: Implementation Planning Evaluation

**Date**: 2026-12-28 | **Module**: `src/graphlox/product/v30_coding_intelligence/implementation_planner.py`  
**Raw Evidence**: `development/v30_dev5_summary.json`, `development/v30_dev5/*.json`

---

## 1. Development Split Planning Results (`N = 5`)

| Task ID | JSON Parse OK? | Planned Target Files (Verified on Disk) | Planned Symbols | Auto-Expanded Symbol Bodies | Plan Gold-File Recall | Planning Verdict |
|---|---|---|---|---:|---:|---|
| `django__django-16256` | **Yes** | `django/db/models/fields/related_descriptors.py` | `create_forward_many_to_many_manager` | 0 | 0.50 | Correct file #1; missed 2nd file (`contenttypes/fields.py`) |
| `matplotlib__matplotlib-24870` | **Yes** | `lib/matplotlib/tri/_tricontour.py` | `_contour_args` | **1** | 0.50 | Correct file #1 & symbol (`_contour_args` auto-fetched!); missed 2nd file (`contour.py`) |
| `pydata__xarray-3993` | **Yes** | `xarray/core/dataset.py` | `Dataset._integrate_one` | 0 | 0.50 | Correct file #1; targeted helper `_integrate_one` instead of `DataArray.integrate` |
| `pytest-dev__pytest-8399` | **Yes** | `src/_pytest/unittest.py` | `_make_xunit_fixture` | **1** | 0.50 | Correct file #1 & symbol (`_make_xunit_fixture` auto-fetched!); missed `python.py` |
| `scikit-learn__scikit-learn-10297` | **Yes** | `sklearn/linear_model/ridge.py` | `RidgeClassifierCV` | **1** | **1.00** | Exact gold file & class (`RidgeClassifierCV.__init__` auto-fetched!) |
| **Summary (`N = 5`)** | **5/5 (100%)** | **5/5 (100% hit >=1 real gold file!)** | — | **3/5 expanded** | **60.0%** | **High localization accuracy; single-file bias on multi-file bugs** |

## 2. Key Planning Insight

- **Strength**: `ImplementationPlanner` achieved **`100%` JSON compliance**, **`0` hallucinated/nonexistent file paths**, **`100%` (`5/5`) hit rate on at least one real gold file**, and automatically fetched exact complete verbatim AST symbol bodies on **`3 / 5` tasks**.
- **Limitation**: On all `4` multi-file tasks (`django-16256`, `matplotlib-24870`, `xarray-3993`, `pytest-8399`), `qwen2.5-coder:7b` planned edits to **only `1` file** (`PlanRec = 0.50`), reflecting a strong single-file planning bias in `7B`. Furthermore, on `sklearn-10297`, appending the auto-expanded `RidgeClassifierCV.__init__` block at the *end* of a `~3,300`-token prompt inside a `4,096`-token context window caused `7B` to attend to the earlier docstring lines (`L1254`) instead of `__init__` (`L1335`).
