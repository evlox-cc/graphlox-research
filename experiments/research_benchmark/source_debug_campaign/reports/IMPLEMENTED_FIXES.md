# GraphLox — Implemented Source-Level Fixes (`v29-source-debug-candidate-01`)

**Date**: 2026-12-28 | **Candidate Version**: `2.9.0-debug-rc1`  
**Isolation Guarantee**: Zero protected or frozen files modified (`ADCO v1.1`, `ADCO v1.2.1`, `Spec 37`, `v2.6`, `v2.7`, `v28-research-candidate-01`, and `v28-coding-reliability-candidate-01` all verified unchanged by SHA-256).

---

## Source Files Created

| File | Purpose | Key Functions / Classes | Linked Root Cause |
|---|---|---|---|
| `src/graphlox/product/v29_debug/__init__.py` | Isolated candidate package exports | Exports `V29DebugEngine`, `DeltaRepoGraphStore`, `BalancedCodingContextPacker`, v29 patch pipeline | Isolation |
| `src/graphlox/product/v29_debug/delta_graph_store.py` | Atomic `O(changed_rows)` WAL SQLite graph persistence with corrupt-DB recovery | `DeltaRepoGraphStore.save_delta()`, `_is_healthy_sqlite()`, `_node_to_row()`, `_edge_to_row()` | `SD-03` |
| `src/graphlox/product/v29_debug/context_builder.py` | Balanced multi-file + AST method drill-down context packer with per-file cached AST parsing | `BalancedCodingContextPacker.pack()`, `_drill_down_python_spans()` (`per_file_cap=0.56` @ 2K, `0.36` @ 4K; `parsed_tree` cache) | `SD-01` |
| `src/graphlox/product/v29_debug/engine.py` | End-to-end isolated candidate engine wiring delta graph + incremental lexical + balanced packer + strict non-prod triggers | `V29DebugEngine.index()`, `.sync()`, `.context()`, `last_sync_telemetry` | `SD-01`, `SD-03` |
| `src/graphlox/product/v29_debug/patch_pipeline.py` | Hardened patch extraction, repetition/truncation detection, strict validator, and atomic multi-edit compiler | `extract_search_replace_blocks_v29()`, `detect_repetition_or_truncation()`, `validate_unified_diff_v29()`, `compile_search_replace_to_diff_v29()`, `EditDiagnostic` | `SD-02` |
| `tests/unit/product/test_v29_debug.py` | Comprehensive regression, edge-case, real `git apply`, delta-sync equivalence, and dual-corrupt recovery test suite | 4 end-to-end tests covering all Phase 5 difficult cases (`235/235` full unit suite passes) | Verification |
