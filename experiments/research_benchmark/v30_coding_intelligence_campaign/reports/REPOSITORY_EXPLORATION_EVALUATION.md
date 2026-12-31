# GraphLox v3.0 — Step 2: Repository Exploration Evaluation

**Date**: 2026-12-28 | **Module**: `src/graphlox/product/v30_coding_intelligence/repository_explorer.py`  
**Raw Evidence**: `development/v30_dev5_summary.json`, `development/v30_dev5/*.json`

---

## 1. Multi-Query GraphLox Exploration Comparison (Dev `N = 5`, `2,000`-Token Budget)

| Task ID | Frozen `v2.9` File Recall (1 call) | `v3.0` Exploration File Recall (avg 2.0 calls) | `v3.0` Retrieval Calls | Notes |
|---|---:|---:|---:|---|
| `django__django-16256` | 0.50 | 0.50 | 2 | Hit `related_descriptors.py`; missed 2nd file `contenttypes/fields.py` |
| `matplotlib__matplotlib-24870` | **1.00** | 0.50 | 2 | Primary budget (`0.72 × 2000 = 1440` tok) kept `_tricontour.py` and dropped `contour.py` |
| `pydata__xarray-3993` | 1.00 | **1.00** | 2 | Hit both `dataarray.py` and `dataset.py` |
| `pytest-dev__pytest-8399` | **1.00** | 0.50 | 2 | Primary `1440`-tok cap kept `unittest.py`, missed `python.py` |
| `scikit-learn__scikit-learn-10297` | 1.00 | **1.00** | 2 | Hit `sklearn/linear_model/ridge.py` |
| **Mean (`N = 5`)** | **90.0%** | **70.0%** | **2.0** | **Honest finding**: splitting `2,000` tokens into `1,440` primary + `560` secondary reduced multi-file recall by `-20 pp` on Dev 5! |

## 2. Honest Engineering Discovery on Token Budget Splitting

Reserving `28%` of a tight `2,000`-token budget for secondary retrieval (`int(2000 * 0.72) = 1,440` tokens for primary `V29DebugEngine.context()`) caused `v3.0`'s primary retrieval to drop the 2nd gold file on `matplotlib-24870` (`contour.py`) and `pytest-8399` (`python.py`) — whereas Frozen `v2.9` allocated all `2,000` tokens to its single balanced primary pass (`90%` Dev 5 recall). Secondary GraphLox queries should add tokens **on top of** a full primary pass (when `num_ctx >= 8192`) rather than cannibalizing a `2,000`-token primary budget.
