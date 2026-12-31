# Complete Task-Level Results (`N = 10` Tasks: 5 Development + 5 Validation)

**Experiment:** `claude_sonnet_56_evaluation`  
**Model (Verified on every run):** `claude-sonnet-5-6`  
**Workflow:** Frozen GraphLox `v3.1` Combined (`3.1.0-ctx-exp1-combined`)  
**Machine-Readable Artifacts:** `development_results.csv`, `validation_results.csv`, `development/<task>__claude_sonnet_56.json`, `validation/<task>__claude_sonnet_56.json`, `development/<task>__best.patch`, `validation/<task>__best.patch`, `api_usage_ledger.jsonl`.

---

## 1. Unified Task-Level Metrics Table (All Separate Metrics Preserved)

| Split | Task ID | Issue OK | FRec | Plan Sym Rec | Ctx Tok | Irrel Files | Plan OK | Plan Gold Rec | Plan Files | Valid Patch | Applied Patch | Files Patched | Patch Gold Cov | Existing Tests | Official Docker | Official F2P Resolved | Calls | Prompt Tok | Comp Tok | Clean Cost | Wall (s) |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|
| Dev | `django__django-16256` | Yes | 1.00 | 0.00 | 2,535 | 2 | No | 0.50 | 2 | Yes | Yes | 2 | 1.00 | No | Yes | **YES** | 5 | 17,536 | 10,552 | \$0.1406 | 83.3 |
| Dev | `matplotlib__matplotlib-24870` | Yes | 1.00 | 0.20 | 2,523 | 2 | No | 1.00 | 2 | Yes | Yes | 2 | 1.00 | **Yes** | Yes | **YES** | 5 | 17,223 | 8,433 | \$0.1188 | 82.6 |
| Dev | `pydata__xarray-3993` | Yes | 1.00 | 0.50 | 2,216 | 1 | No | 1.00 | 2 | Yes | Yes | 2 | 1.00 | No | Yes | No | 5 | 20,256 | 7,472 | \$0.1152 | 251.5 |
| Dev | `pytest-dev__pytest-8399` | Yes | 1.00 | 0.80 | 2,533 | 1 | Yes | 1.00 | 4 | Yes | Yes | 2 | 1.00 | **Yes** | Yes | **YES** | 3 | 10,008 | 4,703 | \$0.0670 | 33.3 |
| Dev | `scikit-learn__scikit-learn-10297` | Yes | 1.00 | 0.50 | 2,390 | 3 | Yes | 1.00 | 2 | Yes | Yes | 2 | 1.00 | **Yes** | Yes | No | 3 | 9,362 | 5,952 | \$0.0782 | 38.0 |
| Val | `astropy__astropy-8707` | Yes | 0.50 | 1.00 | 2,540 | 2 | Yes | 1.00 | 3 | Yes | Yes | 2 | 1.00 | No | Yes | No | 5 | 21,929 | 7,780 | \$0.1217 | 68.8 |
| Val | `django__django-13512` | Yes | 0.50 | 0.00 | 2,418 | 3 | Yes | 0.50 | 2 | Yes | Yes | 1 | 0.50 | **Yes** | Yes | No | 3 | 10,004 | 2,920 | \$0.0492 | 28.2 |
| Val | `matplotlib__matplotlib-25479` | Yes | 0.00 | 0.50 | 2,535 | 4 | Yes | 0.50 | 2 | Yes | Yes | 1 | 0.50 | No | Yes | No | 5 | 19,207 | 7,947 | \$0.1179 | 89.8 |
| Val | `psf__requests-1766` | Yes | 1.00 | 0.00 | 2,546 | 3 | Yes | 1.00 | 2 | Yes | Yes | 2 | 1.00 | No | Yes | No | 5 | 16,951 | 5,000 | \$0.0839 | 192.4 |
| Val | `pydata__xarray-3095` | Yes | 0.50 | 0.125 | 2,262 | 3 | No | 0.50 | 2 | Yes | Yes | 2 | 0.50 | **Yes** | Yes | **YES** | 4 | 13,262 | 6,615 | \$0.0927 | 57.0 |
| **ALL (10)** | **Combined Totals / Means** | **10/10** | **0.75** | **0.36** | **2,450** | **2.4** | **6/10** | **0.80** | **2.3** | **10/10** | **10/10** | **1.8** | **0.85** | **5/10** | **10/10** | **4/10 (40%)** | **4.3** | **15,574** | **6,737** | **\$0.9852** *(clean)* | **92.3** |

*(Note: Total campaign spend including \$0.000082 Phase 2 probe + \$0.076374 pre-fix pilot diagnostic = **\$1.061672** across 49 API calls.)*

---

## 2. Separate Metric Funnel Summary (No Conflation)

| Stage | Development (5) | Validation (5) | Combined (10) |
|---|---:|---:|---:|
| Structured Issue Analysis Valid | 5 / 5 (100%) | 5 / 5 (100%) | **10 / 10 (100%)** |
| Valid Unified Diff Generated | 5 / 5 (100%) | 5 / 5 (100%) | **10 / 10 (100%)** |
| Cleanly Applied (`git apply`) | 5 / 5 (100%) | 5 / 5 (100%) | **10 / 10 (100%)** |
| Existing Base-Repo Tests Passed | 3 / 5 (60%) | 2 / 5 (40%) | **5 / 10 (50%)** |
| Official SWE-bench Docker Executed | 5 / 5 (100%) | 5 / 5 (100%) | **10 / 10 (100%)** |
| **Official `fail_to_pass` Resolved** | **3 / 5 (60%)** | **1 / 5 (20%)** | **4 / 10 (40%)** |
