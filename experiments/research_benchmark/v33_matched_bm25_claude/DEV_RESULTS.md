# Development Split Results (`N = 5` Tasks, `10` Matched Runs)

*(No statistical significance claimed from `N = 5`.)*

| Metric | System A (`bm25`) | System B (`graphlox_v33`) | Difference (`v3.3 − BM25`) |
|---|---:|---:|---:|
| **Pre-Gen Retrieval MRR** (`RAW_RETRIEVAL_RESULTS.json`) | 0.600 | **0.867** | **+0.267** |
| **Pre-Gen Step 2 / Final Gold-File Recall** | 60.0% | **100.0%** | **+40.0 pp** |
| **Pre-Gen Gold-Symbol Recall** | 54.0% | **75.0%** | **+21.0 pp** |
| **Pre-Gen Gold-Line Coverage** | **48.3%** | 28.4% | -19.9 pp |
| **Pre-Gen Relevant Prod Tokens** | **1,795** | 1,573 | -222 tok |
| **Pre-Gen Irrelevant Token Ratio** | **25.6%** | 50.0% | +24.4 pp |
| **Pre-Gen Duplicate Token Ratio** | 13.8% | **12.3%** | **-1.5 pp** |
| **Live Delivered Gold-File Recall** *(w/ shared Step 1 IA)* | 80.0% | **100.0%** | **+20.0 pp** |
| **Live Final Context Tokens (`/3700`)** | 2,091 | 3,155 | +1,064 tok |
| **Valid Unified Diff Rate** | 4 / 5 (80%) | **5 / 5 (100%)** | **+1 task** |
| **Patch Application Rate** | 4 / 5 (80%) | **5 / 5 (100%)** | **+1 task** |
| **Multi-File Patch Completeness** (`4` multi-file tasks) | 1 / 4 (25%) | **4 / 4 (100%)** | **+3 tasks** |
| **Existing Base Test Pass Rate** | 2 / 5 (40%) | **3 / 5 (60%)** | **+1 task** |
| **Official Docker Execution Rate** | 4 / 5 (80%) | **5 / 5 (100%)** | **+1 task** |
| **Official `RESOLVED` Tasks** | **3 / 5 (60%)** | **5 / 5 (100%)** | **+2 tasks** |
| **Inconclusive Tasks** | 0 / 5 (0%) | 0 / 5 (0%) | 0 |
| **Arm API Spend (USD, excl. shared Step 1)** | \$0.4670 | **\$0.4550** | **−\$0.0119 (cheaper!)** |
| **Cost per Resolved Task** | \$0.1557 | **\$0.0910** | **−41.5%** |
| **Mean Retrieval Latency (ms)** | **937 ms** | 1,196 ms | +259 ms |
| **Mean End-to-End Wall Time (s)** | **75.7 s** | 89.5 s | +13.8 s |

### Task-Level Disagreements on Development
- **`django__django-16256`:** `bm25` missed `django/contrib/contenttypes/fields.py` (`FRec=0.50`) → `6/9` F2P passed, `3/9` ERROR (`UNRESOLVED`, \$0.1601). `graphlox_v33` delivered both gold files (`FRec=1.00`) → `9/9` F2P passed (`RESOLVED`, \$0.1452).
- **`matplotlib__matplotlib-24870`:** `bm25` delivered only imports of `contour.py` + `tutorials/introductory/images.py` (`283` tok) → Claude refused to guess (`0` diffs, `UNRESOLVED`, \$0.1013). `graphlox_v33` delivered both `contour.py` and `tri/_tricontour.py` → 1-shot `RESOLVED` (\$0.0720, `47.5 s`).
- **`pydata__xarray-3993`:** Both `RESOLVED` (`2/2` F2P), though `graphlox_v33` produced the complete 2-file patch (`dataarray.py` + `dataset.py`) while `bm25` patched only `dataarray.py`.
- **`pytest-dev__pytest-8399` & `scikit-learn__scikit-learn-10297`:** Both arms `RESOLVED` on Attempt 1.
