# GraphLox Overnight Campaign — Multi-Repository Retrieval Benchmark Report (1,600 Runs)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `retrieval/retrieval_all_1600.csv`, `retrieval/retrieval_all_1600_summary.json`, `retrieval/raw/<task_id>/*.json`

## 1. Experimental Matrix

- **Tasks**: **80** SWE-bench Verified tasks across **12** real-world Python repositories
- **Systems Compared (4)**:
  - `A_bm25_baseline`: Independent conventional BM25 file-level baseline (`bm25_baseline.py`)
  - `B_graphlox_v26`: Unmodified GraphLox v2.6 (`2.6.0-repo-intel`)
  - `C_graphlox_v27`: Unmodified GraphLox v2.7 (`2.7.0-hybrid`)
  - `D_graphlox_v28`: Frozen `v28-research-candidate-01` (`2.8.0-rc1`)
- **Token Budgets (5)**: `500`, `1,000`, `2,000`, `4,000`, `8,000` (exact `tiktoken` verification; **100.0% budget compliance** across all 1,600 runs)
- **Total Completed Runs**: **80 × 4 × 5 = 1,600 retrieval evaluations**

## 2. Overall Results Across All 80 Tasks & 12 Repositories

| Budget | System | File Recall | File Precision | File F1 | Gold-File Hit Rate | Symbol Recall | Mean Query Latency |
|---:|---|---:|---:|---:|---:|---:|---:|
| **500** | BM25 Baseline | 4.0% | 8.8% | 0.054 | 6.3% | 2.1% | 175 ms |
| **500** | GraphLox v2.6 | 9.0% | 12.1% | 0.095 | 13.8% | 2.3% | 2,087 ms |
| **500** | GraphLox v2.7 | 21.5% | 45.0% | 0.276 | 45.0% | 9.9% | 266 ms |
| **500** | **GraphLox v2.8 (Frozen)** | **23.2%** | **47.5%** | **0.294** | **47.5%** | **11.1%** | 928 ms* |
| **1,000** | BM25 Baseline | 13.2% | 23.1% | 0.159 | 25.0% | 6.8% | 169 ms |
| **1,000** | GraphLox v2.6 | 12.0% | 14.3% | 0.117 | 21.3% | 6.4% | 652 ms |
| **1,000** | GraphLox v2.7 | 29.1% | 34.4% | 0.287 | 48.8% | 16.8% | 266 ms |
| **1,000** | **GraphLox v2.8 (Frozen)** | **36.1%** | **41.5%** | **0.354** | **57.5%** | **18.9%** | **145 ms** |
| **2,000** | BM25 Baseline | 22.7% | 21.6% | 0.203 | 38.8% | 12.3% | 177 ms |
| **2,000** | GraphLox v2.6 | 14.8% | 10.6% | 0.105 | 27.5% | 7.7% | 654 ms |
| **2,000** | GraphLox v2.7 | 36.4% | 28.4% | 0.296 | 60.0% | 20.9% | 259 ms |
| **2,000** | **GraphLox v2.8 (Frozen)** | **40.0%** | **30.5%** | **0.321** | **63.8%** | **21.5%** | **154 ms** |
| **4,000** | BM25 Baseline | 33.5% | 20.3% | 0.230 | 55.0% | 21.8% | 171 ms |
| **4,000** | GraphLox v2.6 | 23.8% | 8.9% | 0.111 | 38.8% | 15.5% | 658 ms |
| **4,000** | GraphLox v2.7 | 51.1% | 27.1% | 0.331 | 78.8% | 32.8% | 261 ms |
| **4,000** | **GraphLox v2.8 (Frozen)** | **54.5%** | **29.0%** | **0.353** | **80.0%** | **34.1%** | **163 ms** |
| **8,000** | BM25 Baseline | 48.5% | 15.5% | 0.217 | 72.5% | 29.6% | 180 ms |
| **8,000** | GraphLox v2.6 | 32.8% | 7.3% | 0.105 | 53.8% | 21.8% | 645 ms |
| **8,000** | GraphLox v2.7 | 55.2% | 23.3% | 0.308 | 81.3% | 43.6% | 261 ms |
| **8,000** | **GraphLox v2.8 (Frozen)** | **59.5%** | **25.1%** | **0.333** | **83.8%** | **47.0%** | **174 ms** |

*\*Note on Budget 500 latency for v2.8*: Because `500` was always the first query executed on a freshly instantiated `CandidateV28Engine`, `928 ms` includes one-time cold SQLite page/hash cache loading (`_get_file_hashes_cached()`). On all subsequent budgets (`1K–8K`), warm query latency drops to **`145–174 ms`** — faster than BM25 (`169–180 ms`) and `1.6×` faster than v2.7 (`259–266 ms`).

## 3. Repository-Level Breakdown at 4,000 Tokens (12 Repositories)

| Repository | N | BM25 Recall | v2.6 Recall | v2.7 Recall | **v2.8 Recall** | BM25 F1 | **v2.8 F1** | v2.8 vs BM25 (Recall) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `django/django` | 32 | 36.9% | 22.8% | 54.8% | **54.0%** | 0.259 | **0.382** | **+17.1 pp** |
| `sphinx-doc/sphinx` | 8 | 41.7% | 22.9% | 58.3% | **56.3%** | 0.319 | **0.403** | **+14.6 pp** |
| `sympy/sympy` | 8 | 29.2% | 15.2% | 34.5% | **44.4%** | 0.240 | **0.314** | **+15.2 pp** |
| `pydata/xarray` | 5 | 20.0% | 50.0% | 40.0% | **40.0%** | 0.147 | **0.267** | **+20.0 pp** |
| `pylint-dev/pylint` | 5 | 21.7% | 0.0% | 40.0% | **46.7%** | 0.170 | **0.380** | **+25.0 pp** |
| `matplotlib/matplotlib` | 4 | 0.0% | 0.0% | 16.7% | **41.7%** | 0.000 | **0.334** | **+41.7 pp** |
| `psf/requests` | 4 | 50.0% | 75.0% | 50.0% | **50.0%** | 0.183 | **0.200** | 0.0 pp (SymRec 50% vs 25%) |
| `pytest-dev/pytest` | 4 | 62.5% | 50.0% | 62.5% | **75.0%** | 0.281 | **0.325** | **+12.5 pp** |
| `scikit-learn/scikit-learn` | 4 | 37.5% | 0.0% | 75.0% | **75.0%** | 0.333 | **0.367** | **+37.5 pp** |
| `astropy/astropy` | 3 | 25.0% | 25.0% | 41.7% | **58.3%** | 0.206 | **0.417** | **+33.3 pp** |
| `mwaskom/seaborn` | 2 | 25.0% | 25.0% | 75.0% | **75.0%** | 0.100 | **0.258** | **+50.0 pp** |
| `pallets/flask` | 1 | 0.0% | 0.0% | 100.0% | **100.0%** | 0.000 | **0.400** | **+100.0 pp** |
| **Overall (12 Repos)** | **80** | **33.5%** | **23.8%** | **51.1%** | **54.5%** | **0.230** | **0.353** | **+21.0 pp (11W / 1T / 0L)** |

## 4. Key Retrieval Takeaways

1. **Decisive Generalization Beyond Django**: `v2.8` beats or ties BM25 on **12 out of 12 repositories** at 4,000 tokens (`11` wins, `1` tie, `0` losses) and achieves **80.0% gold-file hit rate** (`64/80` tasks) vs `55.0%` for BM25 and `38.8%` for v2.6.
2. **Token Efficiency**: At just **1,000 tokens**, GraphLox v2.8 achieves **36.1% file recall and 0.354 F1**, surpassing BM25 at **4,000 tokens** (`33.5%` recall, `0.230` F1) — a **`4×` context-budget efficiency advantage** on file localization!
3. **v2.6 Regression Fully Reversed**: While v2.6 trailed BM25 across `1K–8K` (`23.8%` vs `33.5%` at 4K), v2.7 (`51.1%`) and v2.8 (`54.5%`) decisively reverse that deficit with `+30.7pp` recall gain over v2.6 and `4×` lower warm query latency (`163 ms` vs `658 ms`).
