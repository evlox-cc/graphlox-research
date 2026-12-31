# GraphLox — Before / After 3-Way Benchmark Comparison (`Frozen v2.8` vs `Frozen v28-CR` vs `Frozen v29-debug`)

**Date**: 2026-12-28 | **Raw Data**: `benchmarks/bench_80_three_way.json`, `benchmarks/p3_pipeline_replay_20.json`, `performance/django_v29_delta_benchmark.json`, `development/v29_dev5_summary.json`, `validation/v29_val5_summary.json`, `final_heldout/v29_heldout5_summary.json`

---

## 1. Context & Retrieval Quality Across All 80 Tasks & 12 Repositories

| Budget | Metric | Frozen `v2.8` | Frozen `v28-CR` | **Frozen `v29-debug`** | `v29` vs `v2.8` | `v29` vs `v28-CR` |
|---:|---|---:|---:|---:|---:|---:|
| **2,000** | **File Recall (`N = 80`)** | 40.0% | 41.0% | **44.9%** | **+4.9 pp** | **+3.9 pp** |
| **2,000** | **File F1 (`N = 80`)** | 0.321 | — | **0.384** | **+0.063** | — |
| **2,000** | **Gold-Sym Source-Line Coverage (`N = 80`)** | 11.2% | 13.2% | **14.2%** | **+3.0 pp** | **+1.0 pp** |
| **2,000** | **Held-Out 40 Line Coverage** | 14.5% | 15.4% | **18.5%** | **+4.0 pp** | **+3.1 pp** |
| **2,000** | **Irrelevant Context Ratio (`N = 80`)** | 67.8% | **60.4%** | 62.2% | **-5.6 pp** | +1.8 pp |
| **4,000** | **File Recall (`N = 80`)** | **54.5%** | 46.6% | 53.3% | -1.2 pp | **+6.7 pp** |
| **4,000** | **Gold-Sym Source-Line Coverage (`N = 80`)** | 21.1% | **21.7%** | 20.6% | -0.5 pp | -1.1 pp |

---

## 2. Incremental Indexing Performance on Real `django/django` (`2,590` Files, `126,783` Edges)

| Operation | Frozen `v2.8` | Frozen `v28-CR` | **Frozen `v29-debug`** | Improvement vs `v2.8` |
|---|---:|---:|---:|---:|
| **1-File Edit (Total Sync)** | 10,145.0 ms | 4,602.6 ms | **3,553.2 ms** | **`2.86×` faster** |
| **1-File Graph SQLite Persist** | ~4,200 ms (full rewrite) | ~4,200 ms (full rewrite) | **225.4 ms (`delta_wal`)** | **`18.6×` faster** |
| **1-File Lexical SQLite Persist** | ~5,500 ms (full rebuild) | ~260 ms (`incremental`) | **257.5 ms (`incremental`)** | **`21.4×` faster** |
| **Clean-Rebuild Equivalence (Graph + Lexical)** | Full rebuild | Lexical verified | **100% EXACT (`GRAPH=True`, `LEXICAL=True`)** | Verified |
| **Dual Corrupt DB Crash Recovery** | Not tested | Lexical only | **BOTH DBs auto-recovered (`integrity_ok=True`)** | Verified |

---

## 3. Live Coding Evaluation Across All 3 Disjoint Splits (`qwen2.5-coder:7b`, `2,000` Tokens, Official SWE-bench Docker)

| Split (`N` Tasks) | System + Protocol | File Recall | Valid Patches | Cleanly Applied | Official Docker Tests Run | Official `fail_to_pass` Resolved | Mean Prompt / Compl Tokens | Mean Gen Wall Time |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Dev (`5` tasks)** | Frozen `v2.8 + P1` | 80.0% | 2/5 | 0/5 | 0/5 | 0/5 | 2,707 / 298 | 97.5 s |
| **Dev (`5` tasks)** | Frozen `v28-CR + P3` | 70.0% | **3/5** | **3/5** | **3/5** | **1/5 (`sklearn-10297`)** | 2,840 / 320 | 91.2 s |
| **Dev (`5` tasks)** | Frozen `v29-debug + P3` | **90.0%** | 1/5 | 1/5 | 1/5 | 0/5 | 2,864 / 248 | 106.4 s |
| **Validation (`5` unseen)** | Frozen `v2.8 + P1` | **40.0%** | 4/5 | 1/5 | 1/5 | 0/5 | 2,861 / 198 | 88.6 s |
| **Validation (`5` unseen)** | Frozen `v28-CR + P3` | 30.0% | **2/5** | **2/5** | **2/5** | 0/5 | 2,904 / 346 | 118.6 s |
| **Validation (`5` unseen)** | **Frozen `v29-debug + P3`** | **40.0%** | **2/5** | **2/5** | **2/5** | 0/5 | **2,558** / 284 | 105.1 s |
| **Held-Out (`5` locked)** | Frozen `v2.8 + P1` | 53.3% | **5/5** | **3/5** | **3/5** | 0/5 | 2,715 / 333 | 110.0 s |
| **Held-Out (`5` locked)** | Frozen `v28-CR + P3` | 53.3% | 1/5 | 1/5 | 1/5 | 0/5 | 2,763 / 368 | 116.7 s |
| **Held-Out (`5` locked)** | Frozen `v29-debug + P3` | 53.3% | 2/5 | 2/5 | 2/5 | 0/5 | 2,788 / 273 | **102.1 s** |
| **Combined (`15` tasks)** | Frozen `v2.8 + P1` | 57.8% | 11/15 | 4/15 (26.7%) | 4/15 | 0/15 (0%) | 2,761 / 276 | 98.7 s |
| **Combined (`15` tasks)** | **Frozen `v28-CR + P3`** | 51.1% | 6/15 | **6/15 (40.0%)** | **6/15** | **1/15 (6.7%)** | 2,836 / 345 | 108.8 s |
| **Combined (`15` tasks)** | **Frozen `v29-debug + P3`** | **61.1%** | 5/15 | 5/15 (33.3%) | 5/15 | 0/15 (0%) | **2,737** / 268 | 104.5 s |

*Note on `P3` Patch Pipeline Replay (`SD-02`)*: Holding model outputs fixed across all `20` historical `P3` responses, `v29_debug`'s patch pipeline improved clean application from **`7/20 -> 8/20` (`40%`)** (rescuing `matplotlib__matplotlib-14623`) while flagging `2/2` truncated/repetition outputs and atomically rolling back `2/2` partial failures.
