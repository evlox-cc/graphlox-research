# GraphLox — Regression & Unit Test Report

**Date**: 2026-12-28 | **Command**: `.venv/bin/pytest tests/unit/ -q --tb=short`  
**Result**: **`235 / 235` PASSED (0 failed, 0 skipped)**

---

## 1. Test Suite Composition

| Test Scope | Files / Modules Covered | Outcome |
|---|---|---|
| Legacy / Frozen Research Suites (`ADCO v1.1`, `ADCO v1.2.1`, `accel`, `ADCO v1.3`, `live_eval`) | `tests/unit/adco_*`, `tests/unit/live_eval/`, `tests/unit/ingestion/`, `tests/unit/intelligence/`, `tests/unit/optimization/` | **PASS (0 regressions)** |
| Product v2.3–v2.6 Core (`parsers`, `resolver`, `storage`, `sync`, `mcp`, `security`) | `tests/unit/product/test_*.py` | **PASS (0 regressions)** |
| Frozen v2.7 Hybrid Engine | `tests/unit/product/test_v27_hybrid_engine.py` | **PASS (0 regressions)** |
| Frozen v2.8 Research Candidate | `tests/unit/product/test_v28_candidate.py` | **PASS (0 regressions)** |
| Frozen v28-CR Coding Reliability Candidate | `tests/unit/product/test_v28_coding_reliability.py` | **PASS (0 regressions)** |
| **New `v29-source-debug-candidate-01` Suite** | **`tests/unit/product/test_v29_debug.py`** (`4` comprehensive end-to-end tests) | **4 / 4 PASSED (`1.45 s`)** |

---

## 2. New Regression & Difficult Edge-Case Coverage (`test_v29_debug.py`)

1. **`test_sd01_context_ast_drilldown_and_non_prod_isolation`**:
   - Verifies AST class drill-down reaches `__init__` past a 90-line docstring (`RC-CODE-02A`), `"for example"` prose does NOT disable `examples/` attenuation (`RC-CODE-01A`), and exact `tiktoken` budget is respected.
2. **`test_sd02_delimiter_variants_and_truncation_repetition_detection`**:
   - Verifies extraction & exact compilation of observed `matplotlib-14623` `<<<END` delimiter variant, degenerate repetition-loop detection (`matplotlib-25479`), and truncated unclosed diff-fence detection (`suspected_truncation=True`).
3. **`test_sd02_difficult_patch_cases_and_real_git_apply`**:
   - Verifies strict rejection of duplicate/ambiguous anchors, missing anchors, path traversal (`../outside.py`), and duplicate file headers.
   - Verifies atomic all-or-nothing rollback on partial multi-edit failure (`partial_failure_rolled_back=True`, `unified_diff=None`).
   - Verifies multi-file modification with dedented class method (`matched_uniform_indent`, `shift=4`) compiles and applies cleanly via real `git apply --check` & `git apply` in a real temporary Git repository.
4. **`test_sd03_delta_graph_and_lexical_sync_equivalence_and_crash_recovery`**:
   - Verifies `noop` sync, `delta_wal` graph + `incremental` lexical 1-file edit, file delete, file rename, multi-file add/edit.
   - Verifies reloaded delta SQLite DB has **100% identical nodes, edges, file_hashes, zero integrity errors, and identical BM25F top-10 scores (`abs_tol=1e-9`)** vs clean rebuild.
   - Verifies simultaneous corruption of BOTH `repo_graph.sqlite` AND `hybrid_lexical_v29.sqlite` auto-recovers cleanly.
   - Verifies strict isolation of `v2.6`, `v2.7`, frozen `v2.8`, and frozen `v28-CR`.
