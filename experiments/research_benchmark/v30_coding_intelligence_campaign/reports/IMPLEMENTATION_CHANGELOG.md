# GraphLox v3.0 — Implementation Changelog (`v30-coding-intelligence-candidate-01`)

**Date**: 2026-12-28 | **Version**: `3.0.0-ci-rc1`  
**Isolation Guarantee**: Zero modifications to ADCO v1.1/v1.2.1, Spec 37, v2.6, v2.7, Frozen v2.8, Frozen v28-CR, Frozen v2.9, or historical benchmark artifacts.

## New Isolated Modules Created

| File | Role | Key Features |
|---|---|---|
| `src/graphlox/product/v30_coding_intelligence/__init__.py` | Package API exports | Exposes `CodingOrchestrator`, `OrchestratorConfig`, `WorkflowState`, and step components |
| `src/graphlox/product/v30_coding_intelligence/workflow_state.py` | Explicit state machine & telemetry | `WorkflowStage` enum, `AttemptRecord`, `WorkflowState` with call/token/latency accounting |
| `src/graphlox/product/v30_coding_intelligence/issue_analyzer.py` | Step 1: Issue Analysis | Deterministic file/symbol regex extraction + structured JSON LLM `IssueAnalysis` with fallback |
| `src/graphlox/product/v30_coding_intelligence/repository_explorer.py` | Step 2: Multi-Query GraphLox Exploration | Reuses `V29DebugEngine` + adds `get_symbol_source()`, `read_file_lines()`, `find_closest_anchor_lines()`, lazy SQLite test/dep discovery |
| `src/graphlox/product/v30_coding_intelligence/implementation_planner.py` | Step 3: Grounded Planning | Structured JSON `ImplementationPlan` verified against disk + automatic AST expansion of planned target symbols |
| `src/graphlox/product/v30_coding_intelligence/validation_engine.py` | Step 5: Pre-Official Validation | Strict diff validation + isolated git worktree apply + `ast.parse` syntax check + base-repo existing tests ONLY (zero held-out `test_patch` leakage!) |
| `src/graphlox/product/v30_coding_intelligence/revision_controller.py` | Step 6: Grounded Revision | Maps compile anchor misses via `find_closest_anchor_lines()` and test tracebacks via `read_file_lines()` into grounded disk-source revision prompts |
| `src/graphlox/product/v30_coding_intelligence/coding_orchestrator.py` | End-to-End Orchestrator | Deterministic bounded loop (`max_revisions=2`), tracks best-ranked valid patch across attempts |
| `tests/unit/product/test_v30_coding_intelligence.py` | Unit & Integration Tests | End-to-end 7-step mock-LLM workflow test (anchor miss -> disk grounding -> SyntaxError -> multi-file recovery) + explorer tool tests (`237/237` full suite passes) |
