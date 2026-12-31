# GraphLox v2.4 — Regression Report

**Date**: 2026-12-27  
**Test Suite**: `.venv/bin/pytest tests/unit/ -q --tb=short`

---

## 1. Defects Caught & Resolved During v2.4 Testing

1. **Manifest-change invalidation gap in warm no-op sync**: `test_18_incremental_sync_scenarios_match_clean_rebuild` (step `13_14_manifests_and_tsconfig`) caught that comparing only `disc.files` hashes missed `pyproject.toml` package renames. Fixed by computing `manifest_fingerprint` over `disc.packages` and `disc.config_files` and persisting it in `build_metadata`.
2. **SQLite ambiguous `kind` column in JOIN**: `test_lazy_sqlite_queries_do_not_load_full_graph` caught unqualified `kind` in `get_related_nodes_lazy()`. Fixed using table-aliased `_NODE_SELECT_COLS_N`.

---

## 2. Verification Summary

- **Offline Unit & Regression Suite**: `215 / 215 PASSED` (`0` failures, `0` skipped — 211 existing + 4 new v2.4 SQLite storage/lazy/migration/concurrency tests).
- **18/18 Incremental Sync Equivalence**: **PASS** (`incremental_graph == clean_rebuild_graph` across all 18 scenarios).
- **Protected Research Checksums**: **11 / 11 EXACT MATCH**; zero product imports into frozen research namespaces.
- **v2.4 Definition of Done**: **ALL CRITERIA MET**.
