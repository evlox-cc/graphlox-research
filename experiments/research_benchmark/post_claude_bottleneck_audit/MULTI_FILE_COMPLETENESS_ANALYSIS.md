# Multi-File Completeness Analysis (Phase 3 — All 8 Multi-File Tasks)

**Scope:** All 8 multi-file tasks (`4` Dev + `4` Val) from the Claude Sonnet 5.6 evaluation (`5 / 8 [62.5%]` achieved complete multi-file patches covering 100% of gold files; `3 / 8` did not).

---

## 1. Stage-by-Stage Breakdown of All 8 Multi-File Tasks

| Task ID | Split | Gold Files (2 each) | GraphLox Discovered Both? | Delivered Both in Context? | Planned Both? | Patched Both Gold Files? | Exact Stage of Loss (if Incomplete) |
|---|---|---|---|---|---|---|---|
| `django__django-16256` | Dev | `related_descriptors.py`, `contenttypes/fields.py` | **Yes** | **Yes** | No *(fallback named `query.py`)* | **Yes (Complete!)** | N/A — Claude patched both gold files despite fallback plan |
| `matplotlib__matplotlib-24870` | Dev | `contour.py`, `tri/_tricontour.py` | **Yes** | **Yes** | **Yes** | **Yes (Complete!)** | N/A — `v3.1` completeness check forced missing `contour.py` on Att 2 -> **RESOLVED** |
| `pydata__xarray-3993` | Dev | `dataarray.py`, `dataset.py` | **Yes** | **Yes** | **Yes** | **Yes (Complete!)** | N/A — Patched both cleanly (`2/2` F2P passed in replay) |
| `pytest-dev__pytest-8399` | Dev | `python.py`, `unittest.py` | **Yes** | **Yes** | **Yes** | **Yes (Complete!)** | N/A — 1-shot complete 2-file fix -> **RESOLVED** |
| `astropy__astropy-8707` | Val | `card.py`, `header.py` | No *(missed `card.py`)* | No | **Yes** *(Claude recalled `card.py`)* | **Yes (Complete!)** | N/A — Claude recovered `card.py` (`1/1` F2P passed in replay) |
| `django__django-13512` | Val | `admin/utils.py`, `forms/fields.py` | **No** *(missed `admin/utils.py`)* | **No** | **No** | **No (1/2)** | **GraphLox Discovery Failure (RC-04)** |
| `matplotlib__matplotlib-25479` | Val | `cm.py`, `colors.py` | **No** *(0/2 gold!)* | **No** | **No** *(recalled `cm.py` only)* | **No (1/2)** | **GraphLox Discovery Failure (RC-03) + Partial Model Recall (RC-06)** |
| `pydata__xarray-3095` | Val | `indexing.py`, `variable.py` | **No** *(missed `indexing.py`)* | **No** | **No** | **No (1/2, yet RESOLVED!)** | **GraphLox Discovery Failure** (`variable.py` fix alone passed `test_copy[str-True]`) |

---

## 2. Key Conclusions on Multi-File Completeness

1. **100% correlation between discovery and completeness on Claude Sonnet 5.6:** Whenever GraphLox delivered BOTH gold files into context (`4 / 4` Dev multi-file tasks), Claude Sonnet 5.6 produced a **100% complete multi-file patch (`4 / 4`)**! Every single incomplete multi-file patch (`3 / 3`: `django-13512`, `matplotlib-25479`, `xarray-3095`) occurred ONLY when GraphLox failed to discover the second gold file!
2. **Pre-implementation completeness awareness (`MultiFilePlanner`) worked when parsed — and backfired when unparsed (RC-05):**
   - **Positive case (`matplotlib__matplotlib-24870`):** `MultiFilePlanner` knew both `contour.py` and `_tricontour.py` were required before implementation; when Attempt 0 omitted `contour.py`, the completeness check triggered Revision 2 and **directly produced an official resolution**.
   - **Negative case (`django__django-16256`):** Because `plan_parse_ok == False` (JSON truncated by adaptive thinking), the fallback plan heuristically inserted `django/db/models/query.py`. The completeness check then erroneously demanded edits to `query.py` on Attempts 0, 1, and 2 even though Claude had already fixed both true gold files (`related_descriptors.py` + `contenttypes/fields.py`).
3. **Correction implemented (`planning_fixes.py`):** Enforce multi-file completeness **only** when `plan_parse_ok == True` and `>= 2` verified production files exist (never against unparsed heuristic fallback lists).
