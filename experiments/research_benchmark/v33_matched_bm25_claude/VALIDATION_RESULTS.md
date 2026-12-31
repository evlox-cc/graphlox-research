# Validation Split Results (`N = 5` Unseen Tasks, `10` Matched Runs)

*(Validation split was never used to tune `v3.3.0-rc1`; no statistical significance claimed from `N = 5`.)*

| Metric | System A (`bm25`) | System B (`graphlox_v33`) | Difference (`v3.3 − BM25`) |
|---|---:|---:|---:|
| **Pre-Gen Retrieval MRR** (`RAW_RETRIEVAL_RESULTS.json`) | 0.400 | **0.590** | **+0.190** |
| **Pre-Gen Step 2 / Final Gold-File Recall** | 40.0% | **70.0%** | **+30.0 pp** |
| **Pre-Gen Gold-Symbol Recall** | 67.5% | **80.0%** | **+12.5 pp** |
| **Pre-Gen Gold-Line Coverage** | 25.4% | **49.6%** | **+24.2 pp** |
| **Pre-Gen Relevant Prod Tokens** | 777 | **840** | **+63 tok** |
| **Pre-Gen Irrelevant Token Ratio** | 74.0% | **69.2%** | **-4.8 pp** |
| **Pre-Gen Duplicate Token Ratio** | 18.5% | **8.6%** | **-9.9 pp** |
| **Live Delivered Gold-File Recall** *(w/ shared Step 1 IA)* | 70.0% | **80.0%** | **+10.0 pp** |
| **Live Final Context Tokens (`/3700`)** | 2,793 | 2,829 | +36 tok (`+1.3%`) |
| **Valid Unified Diff Rate** | 5 / 5 (100%) | 5 / 5 (100%) | 0 |
| **Patch Application Rate** | 5 / 5 (100%) | 5 / 5 (100%) | 0 |
| **Multi-File Patch Completeness** (`4` multi-file tasks) | 1 / 4 (25%) | **2 / 4 (50%)** | **+1 task** |
| **Existing Base Test Pass Rate** | 2 / 5 (40%) | 2 / 5 (40%) | 0 |
| **Official Docker Execution Rate** | 5 / 5 (100%) | 5 / 5 (100%) | 0 |
| **Official `RESOLVED` Tasks** | **3 / 5 (60%)** | **4 / 5 (80%)** | **+1 task** |
| **Inconclusive Tasks** | 1 / 5 (20%)* | **0 / 5 (0%)** | **-1 task** |
| **Arm API Spend (USD, excl. shared Step 1)** | **\$0.3753** | \$0.3913 | +\$0.0160 |
| **Cost per Resolved Task** | \$0.1251 | **\$0.0978** | **−21.8%** |
| **Mean Retrieval Latency (ms)** | **886 ms** | 1,230 ms | +344 ms |
| **Mean End-to-End Wall Time (s)** | **78.1 s** | 80.2 s | +2.1 s |

*\*`django__django-13512` (`bm25`) returned evaluator verdict `INCONCLUSIVE` due to Django's concatenated subTest line (`BUG-V33-11`); the preserved raw Docker log confirms a genuine `AssertionError` failure on `test_json_display_for_field` (`Ran 35 tests ... FAILED (failures=1)`).*

### Did Development Improvements Generalize to Unseen Validation?
**Yes — directionally, on every primary dimension, at virtually identical context size (`2,829` vs `2,793` tokens, `+1.3%`):**
- On `django__django-13512`, `graphlox_v33`'s **real AST `__init__.py` package re-export provenance** delivered `django/contrib/admin/utils.py` (`FRec=1.00`, even using **538 fewer tokens** than `bm25`: `1,806` vs `2,344`!), enabling a 1-shot 2-file **`RESOLVED`** patch (`35/35 OK`), while `bm25` missed `admin/utils.py` and failed `test_json_display_for_field`.
- On `astropy__astropy-8707`, `psf__requests-1766`, and `pydata__xarray-3095`, both arms achieved `RESOLVED` with `0` regressions (with `v3.3` slightly cheaper on all three!).
- On `matplotlib__matplotlib-25479`, **both** arms missed companion `lib/matplotlib/colors.py` (`Colormap.__copy__`) and produced identical partial patches to `cm.py` → both `UNRESOLVED` (`1` regression).
