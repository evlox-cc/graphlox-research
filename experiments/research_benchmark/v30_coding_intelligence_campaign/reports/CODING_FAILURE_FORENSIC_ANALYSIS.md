# GraphLox v3.0 — Complete Forensic Failure Analysis of Frozen v2.9 (15 Tasks Across Dev, Val & Held-Out)

**Date**: 2026-12-28 | **Frozen Baseline**: `v29-source-debug-candidate-01` (`2.9.0-debug-rc1`)  
**Evidence Inspected**: All `15` Frozen `v2.9` live task logs (`v29_dev5`, `v29_val5`, `v29_heldout5`) plus prior `v2.8` / `v28-CR` raw responses, patches, and official SWE-bench Docker outputs.

---

## 1. Summary Failure Classification Across All 15 Frozen v2.9 Runs

| Failure Category (Phase 2 Taxonomy) | Count (`N = 15`) | % | Tasks (with Direct Raw Evidence) |
|---|---:|---:|---|
| **7. Patch failure** (`SEARCH` verbatim anchor miss on right target file, zero feedback/revision) | **8** | **53.3%** | `django-16256` (Edit #2 missed while #1 & #3 matched!), `matplotlib-24870` (`FRec=1.00`), `xarray-3993` (`FRec=1.00`), `sklearn-10297` (`FRec=1.00`), `django-13512` (`FRec=0.50`), `astropy-14369` (`FRec=0.50`), `django-14631` (`FRec=0.50`), `matplotlib-25775` (`FRec=0.33`) |
| **6. Incorrect code generation / 9. Regression** (patch applied cleanly, failed existing/official tests with zero test-feedback loop) | **5** | **33.3%** | `pytest-8399` (`FRec=1.00`, exit=1, broke 5 existing tests), `requests-1766` (`FRec=1.00`, exit=2), `xarray-3095` (`FRec=0.50`, exit=1), `django-14315` (`FRec=1.00`, exit=1, 9 existing errors), `matplotlib-14623` (`FRec=0.33`, exit=1) |
| **2. Incorrect file localization** (`FRec = 0.00`) | **2** | **13.3%** | `astropy-8707` (`FRec=0.00`, edited `hdu/base.py` instead of `card.py`/`header.py`), `matplotlib-25479` (`FRec=0.00`, 0 blocks extracted) |
| **Official `fail_to_pass` resolved** | **0** | **0.0%** | **0 / 15** |

---

## 2. Why Single-Shot v2.9 Failed Even at `90%` Dev File Recall

1. **Zero Target-Symbol Body Fetch**: On `matplotlib-24870`, `xarray-3993`, `sklearn-10297`, `django-16256`, `django-14631`, and `astropy-14369`, the model identified the **exact right gold file**, yet single-shot `2K` packing only showed a partial window — causing `qwen2.5-coder:7b` to miss exact verbatim lines inside `<<<SEARCH` by 1–3 lines and abort with **zero anchor-grounding feedback** (`8/15 = 53.3%`!).
2. **Zero Existing-Test Validation or Revision Loop**: On `pytest-8399` (`5` existing tests broken!) and `django-14315` (`9` existing test errors!), single-shot `v2.9` never ran the base repository's existing tests and never saw the `AssertionError` / `TypeError` traceback before final submission (`5/15 = 33.3%`!).
3. **Missing MCP / Exploration Primitives (`mcp_server.py` Audit)**: `ProductMCPServer` had `12` graph tools (`graphlox_context`, `graphlox_callers`, `graphlox_tests`, etc.) but lacked:
   - `get_symbol_source(file_path, symbol_name)` (complete AST body of a planned target function/method),
   - `read_file_lines(file_path, start, end)` (exact line window fetch),
   - `find_closest_anchor_lines(file_path, failed_search)` (grounded disk anchor recovery when a SEARCH block misses verbatim).

All three structural gaps directly dictated the design of **`v30-coding-intelligence-candidate-01`**.
