# Task Allocation (`N = 10` Tasks, `20` Matched Evaluations)

| # | Split | Task ID | Repository | Gold Files (Eval Only) | Execution Order | Docker Image Verified |
|---:|---|---|---|---|---|---|
| 1 | Development | `django__django-16256` | `django/django` | `contenttypes/fields.py`, `related_descriptors.py` | `bm25` → `graphlox_v33` | YES |
| 2 | Development | `matplotlib__matplotlib-24870` | `matplotlib/matplotlib` | `contour.py`, `tri/_tricontour.py` | `graphlox_v33` → `bm25` | YES |
| 3 | Development | `pydata__xarray-3993` | `pydata/xarray` | `dataarray.py`, `dataset.py` | `bm25` → `graphlox_v33` | YES |
| 4 | Development | `pytest-dev__pytest-8399` | `pytest-dev/pytest` | `python.py`, `unittest.py` | `graphlox_v33` → `bm25` | YES |
| 5 | Development | `scikit-learn__scikit-learn-10297` | `scikit-learn/scikit-learn` | `ridge.py` | `bm25` → `graphlox_v33` | YES |
| 6 | Validation | `astropy__astropy-8707` | `astropy/astropy` | `card.py`, `header.py` | `graphlox_v33` → `bm25` | YES |
| 7 | Validation | `django__django-13512` | `django/django` | `admin/utils.py`, `forms/fields.py` | `bm25` → `graphlox_v33` | YES |
| 8 | Validation | `matplotlib__matplotlib-25479` | `matplotlib/matplotlib` | `cm.py`, `colors.py` | `graphlox_v33` → `bm25` | YES |
| 9 | Validation | `psf__requests-1766` | `psf/requests` | `auth.py` | `bm25` → `graphlox_v33` | YES |
| 10 | Validation | `pydata__xarray-3095` | `pydata/xarray` | `indexing.py`, `variable.py` | `graphlox_v33` → `bm25` | YES |

- **Total matched pairs:** 10 (5 Development + 5 unseen Validation = **20 live runs**).
- **40-task Held-Out dataset:** **STRICTLY UNTOUCHED** (zero reads, zero executions, asserted in `run_matched_v33_eval.py`).
