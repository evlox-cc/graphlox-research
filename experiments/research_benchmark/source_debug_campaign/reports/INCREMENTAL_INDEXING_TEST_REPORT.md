# GraphLox — Incremental Indexing Test & Django Benchmark Report (`SD-03`)

**Date**: 2026-12-28 | **Raw Data**: `performance/django_v29_delta_benchmark.json`  
**Implementation**: `src/graphlox/product/v29_debug/delta_graph_store.py` (`DeltaRepoGraphStore`) + `v28_coding_reliability/incremental_lexical.py` (`IncrementalLexicalStore`)

---

## 1. Real `django/django` (`2,590` Files, `36,136` Nodes, `126,783` Edges) Benchmark

| Scenario | Frozen `v2.8` | Frozen `v28-CR` | **`v29_debug` Total** | `v29` Breakdown (`compute` / `graph_persist` / `lex_persist`) | Graph / Lexical Mode |
|---|---:|---:|---:|---|---|
| **Cold Full Index** | 14,362.9 ms | 14,672.2 ms | 15,184.2 ms | Full initial build | `full_rewrite` / `full_rebuild` |
| **Warm No-Op Sync** | 1,236.5 ms | 1,169.1 ms | **1,169.2 ms** | Zero disk writes | `noop` / `noop` |
| **1-File Edit (`query.py`)** | 10,145.0 ms | 4,602.6 ms | **3,553.2 ms (`2.86×` vs v2.8!)** | `3,070.3 ms` / **`225.4 ms`** / **`257.5 ms`** | **`delta_wal` (107 nodes, 2 edges)** / **`incremental`** |
| **Delete 1 File (`version.py`)** | — | 4,198.5 ms | **3,246.9 ms** | graph persist **`242.3 ms`** | `delta_wal` / `incremental` |
| **Rename 1 File (`text.py`)** | — | 5,137.1 ms | **3,341.2 ms** | graph persist **`253.0 ms`** | `delta_wal` / `incremental` |
| **Multi-File Edit (3 files)** | — | 4,898.1 ms | **3,388.2 ms** | graph persist **`254.5 ms`** | `delta_wal` / `incremental` |
| **Dual Corrupt DB Crash Recovery** | — | 8,241.1 ms (lex only) | **10,997.2 ms (BOTH DBs!)** | Wiped & rebuilt both DBs cleanly | `full_rewrite` / `full_rebuild` (`integrity_ok=True`) |

---

## 2. Exact Clean-Rebuild Equivalence & Integrity Verification

After sequentially mutating real `django/django` (1-file edit + delete + rename + 3-file edit), we reloaded the delta-persisted SQLite databases from disk and compared against a fresh clean rebuild on the mutated repository:
- **Graph Equivalence**: **`True`** — `36,136 == 36,136` nodes, `126,783 == 126,783` edges, exact `file_hashes` equality, `0` referential integrity errors!
- **Lexical BM25F Equivalence**: **`True`** — exact top-15 file & symbol rank order, `max_score_diff < 1e-9` across all 4 queries!
- **Dual Crash Recovery**: Simultaneously corrupting BOTH `repo_graph.sqlite` AND `hybrid_lexical_v29.sqlite` with invalid bytes triggered clean automatic recovery (`integrity_ok = True`, exact top hit `django/db/models/sql/query.py`).

## 3. Honest Remaining Bottleneck Telemetry (`SD-04`)

Persistence overhead is now completely solved (**`482.9 ms` combined** for BOTH graph and lexical SQLite writes on full Django: **`225.4 ms` graph + `257.5 ms` lexical**, down from `~9,700 ms` in Frozen v2.8 — a **`20×` persistence speedup**!). The remaining `3,070.3 ms` is `IncrementalSyncEngine`'s in-memory `CrossFileResolver.resolve()` re-resolving all 2,590 files' cross-file edges; making `CrossFileResolver` itself incrementally scoped to `changed_files ∪ widened_dependents` is the clear next engineering milestone.
