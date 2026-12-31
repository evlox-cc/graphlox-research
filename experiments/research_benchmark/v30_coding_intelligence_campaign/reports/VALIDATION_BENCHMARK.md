# GraphLox v3.0 — Unseen Validation Benchmark (`v30_val5` vs Frozen `v2.9`)

**Date**: 2026-12-28 | **Raw Data**: `validation/v30_val5_summary.json`, `validation/v30_val5_results.csv`, `validation/v30_val5/*.json`  
**Strict Split Discipline**: `v30-coding-intelligence-candidate-01` was cryptographically frozen (`integrity/frozen_v30_checksums.json`, `9` files) **before** running Validation. Zero tuning performed on Validation. **Final Held-Out (`40` tasks) was preserved completely untouched** for independent future evaluation.

---

## 1. Aggregate Validation Comparison (`N = 5` Unseen Tasks Across `5` Repositories)

| Metric | Frozen `v2.9` (`v29_val5`, Single-Shot) | **Frozen `v3.0` (`v30_val5`, 7-Step)** | Delta |
|---|---:|---:|---:|
| Issue Analysis JSON Parse Rate | N/A | **100.0% (5/5)** | New |
| **Exploration File Recall** | 40.0% | **50.0%** (`astropy-8707` `0.00 -> 0.50`!) | **+10.0 pp** |
| Plan JSON Parse / Gold-File Recall | N/A | **100.0% / 40.0%** | New |
| **Valid & Cleanly Applied Patches** | 2 / 5 (40%) | **3 / 5 (60%)** | **+20.0 pp (`1.5×`)** |
| **Existing Base-Repo Docker Tests Passed** | 0 / 5 (0%) | **1 / 5 (20%)** (`django-13512`) | **+20.0 pp** |
| **Official SWE-bench Docker Executed** | 2 / 5 (40%) | **3 / 5 (60%)** | **+20.0 pp (`1.5×`)** |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0.0 pp (No gain)** |
| Mean Model Calls / Retrieval Calls | 1.0 / 1.0 | 4.6 / 2.0 | `4.6×` calls |
| Mean Prompt / Completion Tokens | 2,558 / 284 | 7,405 / 1,584 | `2.9×` prompt / `5.6×` compl |
| Mean Wall-Clock Latency / Task | 105.1 s | 389.3 s | `3.7×` slower |

---

## 2. Per-Task Unseen Validation Outcomes (`v2.9` vs `v3.0`)

| Task ID | Repo | Frozen `v2.9` | Frozen `v3.0` | `v3.0` Step-by-Step Recovery Evidence |
|---|---|---|---|---|
| `astropy__astropy-8707` | `astropy` | `FRec=0.00`, compile failure | **`FRec=0.50`, `PlanRec=0.50`, APPLIED (`test_failure`)** | Multi-query exploration found `header.py`; Attempt 0 anchor miss -> **Revision 1 recovered to `comp=1 app=1`!** AST validator caught `SyntaxError` on L352; Revision 2 missed anchor |
| `django__django-13512` | `django` | `FRec=0.50`, compile failure | **`FRec=0.50`, APPLIED, ALL existing tests PASSED (`test_failure`)** | Applied on Attempt 0 and passed existing JSONField tests; edited `db/models/fields/json.py` instead of `forms/fields.py` (`PlanRec=0.00`) |
| `matplotlib__matplotlib-25479` | `matplotlib` | `FRec=0.00`, 0 blocks | `FRec=0.00`, `no_applicable_patch` | Retrieval missed gold file; Attempt 0 anchor miss, Attempt 1 no-op, Attempt 2 truncated |
| `psf__requests-1766` | `requests` | `FRec=1.00`, applied (`test_failure`) | `FRec=1.00`, `PlanRec=1.00`, `no_applicable_patch` | Model repeatedly searched for mismatched header line `def build_digest_header(self, method, url):` across all 3 attempts |
| `pydata__xarray-3095` | `xarray` | `FRec=0.50`, applied (`test_failure`) | **`FRec=0.50`, `PlanRec=0.50`, APPLIED (`test_failure`)** | Attempt 0 truncated -> **Revision 1 recovered to `comp=1 app=1`!** AST validator caught `SyntaxError` on L1952; Revision 2 emitted no-op |

## 3. Validation Generalization Verdict

- **Workflow & Grounded Revision Generalized**: On unseen Validation tasks, `v3.0` lifted exploration recall (`40% -> 50%`), lifted clean patch application (`2/5 -> 3/5 = 60%`), and demonstrated **2 real grounded revision recoveries** (`astropy-8707` and `xarray-3095` both recovered from Attempt 0 failure to `comp=1 app=1` on Revision 1!).
- **Primary Metric (`resolved_official_f2p`) Did NOT Improve**: **`0 / 5`** on Validation (`0 / 10` combined across Dev + Val) under local `qwen2.5-coder:7b` (`Q4_K_M`).
