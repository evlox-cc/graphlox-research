# GraphLox v2.3 — Phase 4 Graph & Storage Integrity Validation

**Date**: 2026-12-27  
**Tests**: `test_storage_multi_evidence_folding_schema_check_and_corrupt_recovery`, `test_incremental_sync_equivalence_stable_ids_and_widening`.

| Integrity Property | Verification Result |
|---|---|
| Stable line-independent IDs | **PASS** — Shifting `a.helper` from line 1 to line 3 preserved exact `node_id` (`function_...`). |
| Duplicate declaration collision handling | **PASS** — Two `def helper()` in `dup.py` received distinct salted IDs (`0` integrity errors). |
| Multi-evidence edge folding | **PASS** — Folding `INFERRED` (0.7) + `RESOLVED` (1.0) retained both `EdgeEvidence` records and upgraded edge to `RESOLVED`. |
| Referential integrity (`validate_integrity()`) | **PASS** — `0` errors across `psf/requests` (835 nodes), `pylint` (12,321 nodes), and `django` (48,865 nodes). |
| Atomic persistence & interrupted writes | **PASS** — Leftover `.repo_graph.json.interrupted.tmp` did not corrupt the previously valid `repo_graph.json`. |
| Corrupted index recovery | **PASS** (after **DEF-03** fix) — `status()` reports `corrupted: True, integrity_ok: False` without crashing; `sync()` auto-recovers via full rebuild. |
| Concurrent access | **PASS** — `fcntl.flock` exclusive lock in `RepoGraphStore` + `RLock` in `RepoIntelligenceEngine`; 8-way concurrent MCP calls passed cleanly. |
