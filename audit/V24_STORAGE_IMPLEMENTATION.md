# GraphLox v2.4 — Storage Implementation Report

**Date**: 2026-12-27  
**Modified Modules**:
- `src/graphlox/product/storage.py`
- `src/graphlox/product/sync.py`
- `src/graphlox/product/repo_intel.py`
- `tests/unit/product/test_v24_sqlite_storage.py`

---

## 1. Architecture Implemented (`STORAGE_FORMAT_VERSION = "sqlite-v1"`)

1. **Normalized Indexed SQLite Schema (`.graphlox/repo_graph.sqlite`)**:
   - `meta (key TEXT PRIMARY KEY, value TEXT)` — stores `schema_version` (`2.0.0`), `storage_format` (`sqlite-v1`), `repo_root`, `built_at_utc`, and `build_metadata` (including `manifest_fingerprint`).
   - `files (file_path TEXT PRIMARY KEY, sha256 TEXT)` — O(1) file-hash manifest for incremental diffing.
   - `nodes (...)` — indexed on `file_path`, `file_path_lower`, `name_lower`, `qname_lower`, and `kind`.
   - `edges (...)` — composite `PRIMARY KEY (source_id, target_id, kind)` plus indexes on `target_id` and `kind`.
2. **Streaming Crash-Safe Persistence**:
   - Builds the SQLite database in a temporary file in `.graphlox/` using `PRAGMA journal_mode=DELETE; synchronous=OFF; temp_store=MEMORY` via streaming generators into `executemany()` (zero `to_dict()` RAM duplication).
   - Atomically swaps into place with `os.replace()` (clearing stale `-wal`/`-shm` sidecars) and enables `PRAGMA journal_mode=WAL; synchronous=NORMAL` for concurrent multi-reader access.
3. **Lossless Compact Evidence Encoding**:
   - Single default `EdgeEvidence` records matching `(evidence_type, source_file, line_no, confidence)` with empty `detail` are stored as `NULL` and reconstructed identically on read; multi-evidence edges store compact JSON.
4. **Lazy SQLite Query Layer**:
   - `RepoIntelligenceEngine.status()`, `get_node()`, `get_neighbors()`, `callers()`, `callees()`, and `importers()` execute directly against indexed SQLite tables when `self._graph is None`, avoiding full-graph RAM loading.
5. **Warm No-Op Sync Short-Circuit**:
   - `IncrementalSyncEngine.sync()` compares `cur_hashes == prev_hashes` AND `cur_manifest_fp == prev_manifest_fp` (covering `pyproject.toml`, `package.json`, `tsconfig.json`, etc.), skipping redundant re-parsing, re-resolution, and re-writing when nothing changed.
6. **Backward Compatibility, Migration & Recovery**:
   - Legacy `.graphlox/repo_graph.json` files load transparently; `migrate_json_to_sqlite(keep_backup=True)` converts them with a `.graphlox/repo_graph.json.bak` backup.
   - Corrupted `.sqlite` or `.json` files are reported cleanly by `status()` (`corrupted: True, integrity_ok: False`) and automatically recovered via full rebuild on `sync()`.
