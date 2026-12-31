# GraphLox Final Product Architecture (`v2.2.0-repo-intel`)

**Date**: 2026-12-27  
**Isolation Boundary**: All new repository intelligence, polyglot parsing, cross-file resolution, incremental sync, and MCP/agent integration modules live strictly under `src/graphlox/product/` and `skills/graphlox/`. Frozen research namespaces (`src/graphlox/adco_v121/`, `src/graphlox/optimization/`, `src/graphlox/intelligence/`, `src/graphlox/live_eval/`, `research/`) remain 100% untouched.

---

## 1. Layered Architecture

```text
+-------------------------------------------------------------------------+
|  Agent Integration Layer (Model-Agnostic)                               |
|  - CLI (`graphlox repo init|index|sync|context|status|affected|mcp`)    |
|  - MCP Server (`product/mcp_server.py`: 11 typed JSON-RPC 2.0 tools)    |
|  - Portable Agent Skill (`skills/graphlox/SKILL.md`)                    |
+-------------------------------------------------------------------------+
                                   |
+-------------------------------------------------------------------------+
|  Task-Aware Retrieval & Context Delivery Layer                          |
|  - TaskUnderstandingEngine (`product/task_understanding/`)              |
|  - HybridCandidateDiscovery + FilteredLiteralIndex (`product/discovery`) |
|  - Task-Policy Traversal, shortest_path(), affected() (`product/traversal`)|
|  - SourceGroundedContextBuilder + PatchReadiness (`product/context_builder`)|
|  - TaskAwareRanker + TokenBudgetManager (`product/ranking.py`)          |
+-------------------------------------------------------------------------+
                                   |
+-------------------------------------------------------------------------+
|  Unified Versioned Graph & Incremental Sync Layer                       |
|  - RepoGraph (`product/graph_model.py`, schema v2.0.0, 16 node / 16 edge|
|    types, 5-level evidence model, integrity validator)                  |
|  - Atomic Persistence (`product/storage.py`, `.graphlox/repo_graph.json`)|
|  - IncrementalSyncEngine (`product/sync.py`: SHA-256 cache, dependency- |
|    aware invalidation widening, file lock, full-rebuild fallback)       |
+-------------------------------------------------------------------------+
                                   |
+-------------------------------------------------------------------------+
|  Polyglot Extraction & Cross-File Resolution Layer                      |
|  - RepoDiscovery (`product/discovery_repo.py`: .gitignore, symlinks,    |
|    size caps, monorepo/package manifests, 14+ languages)                |
|  - LanguageAdapter Registry (`product/parsers/`: Python AST + 13        |
|    language adapters for JS/TS/TSX/Go/Rust/Java/C/C++/C#/PHP/Ruby/      |
|    Kotlin/Swift, extensible + optional Tree-sitter hook)                |
|  - CrossFileResolver (`product/resolver.py`: imports, re-exports,       |
|    tsconfig aliases, workspace packages, scoped calls, inheritance,     |
|    implements, overrides, instantiates, tests, external stubs)          |
+-------------------------------------------------------------------------+
```

---

## 2. Core Contracts

- **Evidence Model**: `EXTRACTED` (syntax-level) → `RESOLVED` (bound to real declaration) → `INFERRED` (contextual/structural) → `AMBIGUOUS` (multiple candidates retained) → `UNRESOLVED` (missing target retained; external dependencies minted as `EXTERNAL_DEPENDENCY` nodes).
- **Stable Identity**: Line-number-independent SHA-256 IDs (`<kind>_<sha256(file:kind:qualified:salt)[:16]>`) with collision disambiguation.
- **Exact Source Guarantee**: Graph metadata stores structural facts + `(file_path, start_line, end_line, file_sha256)`; source text is ALWAYS read verbatim from disk and verified against `file_sha256` before delivery.
