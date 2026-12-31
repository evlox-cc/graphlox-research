# Task-by-Task Execution Timeline & Failure Traceability (`N = 10`)

**Machine-Readable Evidence:** `task_traceability.json`, `task_traceability.csv`, `harness_replay_evidence.json`.

---

## 1. Complete 10-Task Traceability Matrix

| Split | Task ID | Gold Files | Retrieved Files (`v3.1` Combined) | Planned Files (Verified) | Modified Files (Best Patch) | Valid / Applied | Existing Base Tests | Historical Official F2P | Primary Cause | Secondary Cause |
|---|---|---|---|---|---|---|---|---|---|---|
| Dev | `django__django-16256` | `related_descriptors.py`, `contenttypes/fields.py` | `related_descriptors.py`, `query.py`, `contenttypes/fields.py`, `utils.py` | `related_descriptors.py`, `query.py` *(fallback)* | `related_descriptors.py`, `contenttypes/fields.py` | Yes / Yes | No *(new test module)* | **RESOLVED (9/9 F2P)** | None | RC-05 (2 wasted fallback retries) |
| Dev | `matplotlib__matplotlib-24870` | `contour.py`, `tri/_tricontour.py` | `_tricontour.py`, `contour.py`, `colorbar.py`, `_tri.h` | `_tricontour.py`, `contour.py` *(fallback)* | `_tricontour.py`, `contour.py` | Yes / Yes | **Yes (65/65)** | **RESOLVED (1/1 F2P)** | None | RC-05 (`plan_parse_ok=False`) |
| Dev | `pydata__xarray-3993` | `dataarray.py`, `dataset.py` | `dataset.py`, `dataarray.py`, `parallel.py` | `dataset.py`, `dataarray.py` *(fallback)* | `dataarray.py`, `dataset.py` | Yes / Yes | No *(5 pre-existing)* | Not resolved (`exit=1`) | **RC-01** (Harness `exit_code` false-negative; 2/2 F2P PASS, 0 regs) | RC-05 (`plan_parse_ok=False`) |
| Dev | `pytest-dev__pytest-8399` | `python.py`, `unittest.py` | `unittest.py`, `python.py`, `test_unittest.py` | `unittest.py`, `python.py`, `test_unittest.py`, `fixtures.py` | `unittest.py`, `python.py` | Yes / Yes | **Yes** | **RESOLVED (1/1 F2P)** | None | None |
| Dev | `scikit-learn__scikit-learn-10297` | `ridge.py` | `ridge.py`, `test_ridge.py`, `__init__.py`, `coordinate_descent.py` | `ridge.py`, `test_ridge.py` | `ridge.py`, `test_ridge.py` | Yes / Yes | **Yes (28/28)** | Not resolved (`test_patch` fail) | **RC-02** (`test_ridge.py` collision with held-out `test_patch`) | None |
| Val | `astropy__astropy-8707` | `card.py`, `header.py` | `hdu/base.py`, `hdu/hdulist.py`, `header.py` *(missed `card.py`)* | `header.py`, `card.py`, `test_header.py` | `header.py`, `card.py` | Yes / Yes | No *(2 pre-existing)* | Not resolved (`exit=1`) | **RC-01** (Harness `exit_code` false-negative; 1/1 F2P PASS, 0 regs) | Retrieval missed `card.py` (Claude recovered) |
| Val | `django__django-13512` | `admin/utils.py`, `forms/fields.py` | `json.py`, `jsonb.py`, `forms/fields.py`, `test_jsonfield.py` *(missed `admin/utils.py`)* | `forms/fields.py`, `test_jsonfield.py` | `forms/fields.py` | Yes / Yes | **Yes (35/35)** | Not resolved (`1/35` failed) | **RC-04** (Retrieval missed `django/contrib/admin/utils.py`) | None |
| Val | `matplotlib__matplotlib-25479` | `cm.py`, `colors.py` | `_cm.py`, `pyplot.py`, `ticker.py`, `boilerplate.py` *(0/2 gold!)* | `cm.py`, `test_colors.py` | `cm.py` | Yes / Yes | No (`4/266` failed) | Not resolved (`4/266` failed) | **RC-03** (Retrieval missed `cm.py` & `colors.py`) | RC-06 (Partial companion edit) |
| Val | `psf__requests-1766` | `requests/auth.py` | `auth.py`, `utils.py`, `test_requests.py`, `sessions.py` | `auth.py`, `test_requests.py` | `auth.py`, `test_requests.py` | Yes / Yes | No *(2 pre-existing)* | Not resolved (`exit=1`) | **RC-01** (Harness `exit_code` false-negative; 6/6 F2P PASS, 0 regs) | RC-02 (edited `test_requests.py` w/o conflict) |
| Val | `pydata__xarray-3095` | `indexing.py`, `variable.py` | `dataset.py`, `variable.py`, `dataarray.py`, `common.py` *(missed `indexing.py`)* | `dataset.py`, `variable.py` *(fallback)* | `variable.py`, `dataset.py` | Yes / Yes | **Yes** | **RESOLVED (1/1 F2P, 254 passed)** | None | Retrieval missed `indexing.py`; RC-05 |
