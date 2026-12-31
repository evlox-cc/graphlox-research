# GraphLox v3.0 — Multi-Step Coding Workflow Architecture (`v30-coding-intelligence-candidate-01`)

**Date**: 2026-12-28 | **Version**: `3.0.0-ci-rc1` | **Package**: `src/graphlox/product/v30_coding_intelligence/`

---

## 1. Explicit 7-Step Closed-Loop State Machine

```text
INIT
  │
  ▼
STEP 1: ISSUE_ANALYSIS (`issue_analyzer.py`)
  │  Deterministic regex/AST hint extraction + bounded JSON LLM call (320 tok)
  │  -> bug_summary, current/expected behavior, constraints, target_files/symbols, search_queries
  ▼
STEP 2: REPOSITORY_EXPLORATION (`repository_explorer.py`)
  │  Reuses Frozen `V29DebugEngine` (primary + follow-up GraphLox queries, bounded <=3 calls)
  │  + lazy SQLite graph queries (related tests & deps) + exact AST `get_symbol_source()`
  ▼
STEP 3: IMPLEMENTATION_PLANNING (`implementation_planner.py`)
  │  Bounded JSON LLM plan (360 tok): root_cause, files_to_modify, symbols_to_modify, changes, risks
  │  -> Deterministically verifies every planned file exists on disk
  │  -> Automatically fetches COMPLETE verbatim AST bodies of planned target symbols BEFORE coding!
  ▼
STEP 4: IMPLEMENTATION (`coding_orchestrator.py`)
  │  Multi-file verbatim `FILE:` / `<<<SEARCH` / `===` / `>>>END` compiled atomically via `v29_debug`
  ▼
STEP 5: VALIDATION (`validation_engine.py`)  [ZERO HELD-OUT TEST LEAKAGE!]
  │  1. Strict diff grammar & path confinement (`validate_unified_diff_v29`)
  │  2. Isolated git worktree `git apply --check` + `git apply`
  │  3. Python `ast.parse()` syntax check on EVERY modified `.py` file
  │  4. Existing base-repo tests ONLY in Docker (NEVER applies held-out `test_patch`!)
  │
  ├── Passed -> FINAL_READY
  └── Failed & revisions < 2 ──► STEP 6: FAILURE_ANALYSIS_REVISION (`revision_controller.py`)
                                   • Anchor miss -> `find_closest_anchor_lines()` fetches exact 38 verbatim disk lines!
                                   • Syntax/Test fail -> parses traceback file/line & fetches exact 30 verbatim disk lines!
                                   • Feeds real error + real disk lines back to Step 4 (max 2 revisions)
  ▼
STEP 7: FINAL OFFICIAL SWE-BENCH VERIFICATION (External Harness Only)
  Applies `state.best_patch` + official held-out `test_patch` inside official SWE-bench Docker image.
```

---

## 2. MCP & GraphLox Tool Integration Audit (Phase 4)

- **Reused without duplication**: `V29DebugEngine.context()`, `DeltaRepoGraphStore` lazy SQL queries (`query_nodes_by_file_lazy`, `query_edges_for_node_lazy`, `get_node_lazy`), `extract_search_replace_blocks_v29()`, `compile_search_replace_to_diff_v29()`, `validate_unified_diff_v29()`, `detect_repetition_or_truncation()`.
- **Three new tool primitives added in `RepositoryExplorer` (closing gaps found in `mcp_server.py`)**:
  1. `get_symbol_source(rel_path, symbol_name)`: exact complete AST function/method/class body (skipping 90-line docstrings to deliver `__init__` for huge classes).
  2. `read_file_lines(rel_path, start_line, end_line)`: path-confined verbatim disk line window.
  3. `find_closest_anchor_lines(rel_path, failed_search_block)`: deterministic SequenceMatcher locator surfacing the exact 38 real disk lines around a mismatched SEARCH anchor.
