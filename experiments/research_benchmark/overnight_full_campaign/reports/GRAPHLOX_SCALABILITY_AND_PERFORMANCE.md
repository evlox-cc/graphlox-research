# GraphLox Overnight Campaign — Repeated Scalability, Latency & Memory Profiling

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `performance/repeated_scalability.json`  
**Methodology**: **3 independent isolated subprocess trials** per repository scale on Intel Core i9-9900K (8C/16T, 16 GB RAM, macOS 15.8.4), reporting `mean ± std` (and median) across cold index, no-op sync, 1-file incremental edit (in isolated git worktree), cold/warm queries (`BM25`, `v2.6`, `v2.7`, `v2.8`), peak RSS, and SQLite storage footprint.

## 1. Repository Scales & Graph Sizes

| Scale Tier | Repository | Indexed Files | Graph Nodes | Graph Edges | Graph DB | Lexical DB | Total SQLite Storage | Peak RSS (Mean ± Std) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Small** | `psf/requests` | 76 | 893 | 2,924 | 1.41 MB | 0.84 MB | **2.25 MB** | **138.5 ± 5.1 MB** |
| **Medium** | `pylint-dev/pylint` | 1,391 | 9,873 | 26,045 | 14.06 MB | 6.43 MB | **20.50 MB** | **200.4 ± 2.8 MB** |
| **Large** | `django/django` | 2,590 | 36,146 | 126,920 | 60.66 MB | 24.34 MB | **85.00 MB** | **529.1 ± 7.2 MB** |

*(Historical comparison: Peak RSS on `django/django` dropped from `~1,300 MB` in v2.2 JSON storage to **`529.1 MB`** (`2.46×` reduction), and disk footprint dropped from `~128 MB` JSON to `60.66 MB` graph SQLite + `24.34 MB` lexical SQLite.)*

## 2. Indexing & Incremental Sync Latency (Mean ± Std across 3 Trials)

| Scale Tier | BM25 Cold Index | GraphLox Cold Full Index | Warm No-Op Sync | 1-File Incremental Edit | Files Reparsed |
|---|---:|---:|---:|---:|---:|
| **Small (`requests`)** | 247.1 ± 5.9 ms | 512.9 ± 9.1 ms | **18.3 ± 0.5 ms** | 285.1 ± 8.6 ms | 1 |
| **Medium (`pylint`)** | 1,152.7 ± 272.2 ms | 3,321.2 ± 176.2 ms | **311.2 ± 2.2 ms** | 2,504.3 ± 38.6 ms | 1 |
| **Large (`django`)** | 4,139.4 ± 450.0 ms | 14,362.9 ± 525.4 ms | **1,236.5 ± 367.3 ms** | 10,145.0 ± 246.9 ms* | 1 |

*\*Honest Engineering Bottleneck Identified (`RC-11`)*: Although `IncrementalSyncEngine` correctly reparsed **only `1` modified file** (`inc_files_reindexed = 1`), `HybridLexicalStore.build_from_graph()` currently rebuilds the entire `hybrid_lexical.sqlite` table whenever `corpus_fingerprint` changes, causing `10.15 s` latency on a 1-file Django edit. Implementing per-file incremental SQLite upsert/delete in `HybridLexicalStore` is our #1 engineering optimization for `v2.9` (expected to cut Django 1-file update from `~10 s` to `< 1.5 s`).

## 3. Query & Context Assembly Latency at 4,000 Tokens (Mean ± Std across 3 Trials)

| Scale Tier | BM25 Query | v2.6 Cold / Warm | v2.7 Cold / Warm | **v2.8 Cold / Warm** | v2.8 Warm vs v2.6 | v2.8 Warm vs BM25 |
|---|---:|---:|---:|---:|---:|---:|
| **Small (`requests`)** | 60.4 ± 0.9 ms | 83.9 / 50.5 ms | 25.3 / 23.2 ms | 26.0 / **21.6 ± 0.7 ms** | **2.34× faster** | **2.80× faster** |
| **Medium (`pylint`)** | 61.5 ± 0.4 ms | 579.5 / 210.6 ms | 82.1 / 61.0 ms | 105.2 / **61.1 ± 1.7 ms** | **3.45× faster** | **1.01× faster** |
| **Large (`django`)** | 73.0 ± 0.2 ms | 2,694.4 / 734.6 ms | 175.1 / 126.2 ms | 181.8 / **69.4 ± 1.9 ms** | **10.58× faster** | **1.05× faster** |

**Key Latency Breakthrough (`RC-06`)**: Caching `file_hashes` by SQLite `st_mtime` cut warm `django/django` query latency from `734.6 ms` (v2.6) and `126.2 ms` (v2.7) down to **`69.4 ms`** — **10.6× faster than v2.6, 1.82× faster than v2.7, and faster than conventional BM25 (`73.0 ms`) even on a 2,590-file, 126,920-edge repository!**
