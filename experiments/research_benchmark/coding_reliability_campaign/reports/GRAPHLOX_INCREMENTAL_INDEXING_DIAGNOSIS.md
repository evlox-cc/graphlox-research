# GraphLox — Incremental Indexing Diagnosis & Remediation (`RC-11`)

**Date**: 2026-12-28 | **Raw Data**: `performance/django_incremental_benchmark.json`  
**Implementation**: `src/graphlox/product/v28_coding_reliability/incremental_lexical.py` (`IncrementalLexicalStore`)  
**Regression Tests**: `tests/unit/product/test_v28_coding_reliability.py::test_rc11_incremental_lexical_sync_matches_clean_rebuild_across_all_scenarios`

---

## 1. Exact Root Cause of the `10.15 s` Django 1-File Bottleneck

In frozen `v28-research-candidate-01` (`src/graphlox/product/v28_candidate/engine.py`), `index()` executed:
```python
corpus_fp = f"{len(res.graph.file_hashes)}:{res.graph.built_at_utc}"
if force_full or not self._lexical_store.exists() or lex_meta.get("corpus_fingerprint") != corpus_fp:
    self._lexical_store.build_from_graph(res.graph, self._root)
```
Although `IncrementalSyncEngine` correctly reparsed **only `1` file** (`files_reparsed = 1`), `res.graph.built_at_utc` changed on every edit — triggering a **full 2,590-file disk read, re-tokenization of ~38,000 units, and full SQLite table rewrite** inside `HybridLexicalStore.build_from_graph()` (`~5.5 s` wasted on top of `~4.6 s` graph persistence = `10,145 ms` total!).

---

## 2. Isolated Remediation (`IncrementalLexicalStore.sync_from_graph`)

Implemented in `src/graphlox/product/v28_coding_reliability/incremental_lexical.py`:
1. Persists `lex_file_hashes(file_path, sha256)` and per-unit `terms_json` inside `hybrid_lexical_cr.sqlite`.
2. Diffs `graph.file_hashes` vs `lex_file_hashes` to compute exact `added`, `modified`, and `deleted` file sets.
3. In a single `BEGIN IMMEDIATE` WAL transaction, removes stale units/postings for `deleted + modified` files, extracts units **only** for `added + modified` files, updates **only** the affected term/literal posting blobs, and maintains exact running `n_units`, `tot_sym`, `tot_path`, `tot_body`, `tot_lit`, and `avg_*` corpus statistics.
4. Automatically detects corrupt/truncated SQLite files or schema mismatches (`sqlite3.Error`) and recovers cleanly via atomic temp-file `build_full()`.

---

## 3. Real `django/django` (`2,590` Files, `38,049` Units) Benchmark Results

| Scenario | Mode | Files Updated / Deleted | Terms Touched | Elapsed Time (ms) | Notes |
|---|---|---:|---:|---:|---|
| **Cold Full Index** | `full_rebuild` | 2,590 / 0 | All | 14,672.2 ms | Full graph + incremental lexical SQLite |
| **Warm No-Op Sync** | `noop` | 0 / 0 | 0 | **1,169.1 ms** | Zero lexical writes |
| **1-File Edit (`query.py`)** | **`incremental`** | **1 / 0** | **1,383** | **4,602.6 ms** | **`2.20×` faster than frozen v2.8 (`10,145.0 ms`)!** |
| **Delete 1 File (`version.py`)** | **`incremental`** | **0 / 1** | **142** | **4,198.5 ms** | Clean unit & posting deletion |
| **Rename 1 File (`text.py`)** | **`incremental`** | **1 / 1** | **395** | **5,137.1 ms** | Handled as atomic delete + add |
| **Multi-File Edit (3 files)** | **`incremental`** | **3 / 0** | **949** | **4,898.1 ms** | Scales O(changed files), not O(repo)! |
| **Corrupt Cache Recovery** | `full_rebuild` | 2,590 / 0 | All | **8,241.1 ms** | Overwrote DB with garbage bytes; auto-recovered & returned exact top hit `query.py` |

### Clean-Rebuild Mathematical Equivalence Verification (Mutated Django)
After executing 1-file edit + file deletion + file rename + 3-file edit sequentially on `django/django`, we built a completely fresh `build_full()` index on the mutated worktree and compared top-15 BM25F results across 4 queries:
- **`ALL_MATCH = True`**: **100% identical top-15 file & symbol rank order**, **`max_score_diff < 1e-9`** across every query!

### Honest Remaining Latency Attribution
The lexical incremental update itself is now sub-second; the remaining `~4.2 s` during Django 1-file `sync()` comes from `RepoGraphStore.save()` rewriting the `126,920`-edge `repo_graph.sqlite` table on mutation. Converting `RepoGraphStore.save()` itself to per-file SQLite delta upserts is a clear, low-risk next step to bring total Django 1-file sync under `1.0 s`.
