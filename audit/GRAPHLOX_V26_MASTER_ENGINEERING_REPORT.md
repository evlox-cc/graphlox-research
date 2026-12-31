# GraphLox v2.3 → v2.6 — Master Engineering Report

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Engine Version**: `2.6.0-repo-intel` | **Context Contract**: `2.6.0` | **Graph Schema**: `2.0.0` | **Storage Format**: `sqlite-v1`  
**Final Readiness Verdict**: **`PRODUCTION CANDIDATE`** *(for local Python-first & polyglot CLI/MCP workflows; external IDE live client tests remain `BLOCKED` due to unavailable local IDE binaries)*

---

## 1. Starting Architecture (v2.2.0-repo-intel)

At the start of this roadmap, GraphLox's isolated product engine (`src/graphlox/product/`) provided polyglot repository discovery, a Python `ast` adapter, lightweight structural adapters for 13 other languages, a schema-v2.0.0 graph model, cross-file resolver, pretty-printed JSON persistence (`.graphlox/repo_graph.json`), incremental sync, task-aware retrieval, CLI (`graphlox repo`), 11 MCP tools, and an agent skill. Key bottlenecks were `1,327 MB` peak RSS and `128.1 MB` JSON storage on `django/django`, lack of Python syntax-error recovery, flat method scoping in several non-Python adapters, and absence of an MCP sync tool or formal versioned context contract.

---

## 2. v2.3 Reliability Baseline

- Independently re-verified `211 / 211` offline unit tests, `18 / 18` incremental sync equivalence scenarios, `0` referential integrity errors across `requests`, `pylint`, and `django`, all 4 security/reliability fixes (**DEF-01** secret redaction, **DEF-02** MCP bounds, **DEF-03** corrupt graph recovery, **DEF-04** repo-root path confinement), and `11 / 11` protected research checksums.
- Deliverable: `audit/V23_RELEASE_BASELINE.md`.

---

## 3. v2.4 Scalability & Storage Engineering

- **Empirical Memory Profiling (`django/django`, 2,989 files, 48,865 nodes, 176,836 edges)**: Proved that steady-state `RepoGraph` uses only `126.4 MB` traced heap (`494.8 MB` RSS), while `to_dict()` + `json.dumps(..., indent=2)` caused a **`+782 MB` traced / `+1,360 MB` RSS spike** (`1,855 MB` RSS, `20.3s` write, `11.0s` read).
- **Implemented Normalized Indexed SQLite (`storage.py`, `sync.py`, `repo_intel.py`)**:
  - Streaming `executemany()` writes into `.graphlox/repo_graph.sqlite` with atomic temp-file replacement and WAL multi-reader concurrency.
  - Lossless compact canonical evidence encoding (`NULL` for default single-evidence edges).
  - Lazy O(log N) SQLite queries (`status`, `get_node`, `get_neighbors`, `callers`, `callees`, `importers`) without loading the full graph into RAM.
  - Manifest-fingerprint-aware warm no-op sync short-circuit.
  - Transparent legacy `.graphlox/repo_graph.json` loading and `migrate_json_to_sqlite(keep_backup=True)`.
- Deliverables: `V24_MEMORY_PROFILING.md`, `V24_STORAGE_ARCHITECTURE_COMPARISON.md`, `V24_STORAGE_IMPLEMENTATION.md`, `V24_PERFORMANCE_COMPARISON.md`, `V24_REGRESSION_REPORT.md`.

---

## 4. v2.5 Deep Polyglot Code Intelligence

- **Tree-Sitter Python CST Error-Recovery Fallback (`python_adapter.py`)**: Retains fast stdlib `ast` for valid Python and automatically falls back to `tree-sitter==0.27.0` + `tree-sitter-python==0.25.0` (with column-0 valid-block recovery for unclosed delimiters) on `SyntaxError`, recovering valid sibling classes, constructors, methods, tests, and imports while preserving `parse_errors`.
- **Upgraded 13-Language Structural+ Adapters (`polyglot_adapters.py`)**:
  - Comment/string-safe brace block span tracking (`_find_brace_block_end`).
  - Multi-line ES imports, TypeScript `namespace`, Jest/Vitest/Mocha `describe`/`it`/`test`.
  - Rust `impl` / `impl Trait for Struct` method scoping, `#[test]`, `macro_rules!`, `pub use` re-exports.
  - Go generic functions, `type` aliases, `Benchmark*` tests.
  - Class-scoped methods and test annotations (`@Test`, `[Fact]`, `[Test]`, `func test*`, C/C++ `#define`) across Java, C#, Kotlin, Swift, C, C++, PHP, Ruby.
- Deliverables: `V25_PARSER_ARCHITECTURE.md`, `V25_LANGUAGE_CAPABILITY_MATRIX.md`, `V25_DEEP_PARSING_VALIDATION.md`, `V25_CROSS_LANGUAGE_RESOLUTION.md`, `V25_GRAPH_SCHEMA_CHANGES.md`, `V25_RETRIEVAL_INTEGRATION.md`, `V25_REGRESSION_REPORT.md`.

---

## 5. v2.6 AI Agent Interoperability

- **MCP Server (`mcp_server.py`)**: Upgraded to 12 tools (added `graphlox_sync`), added MCP spec `notifications/initialized` and `ping` handlers, and verified end-to-end stdio JSON-RPC 2.0 subprocess transport (`graphlox repo mcp --root <path>`).
- **Model-Agnostic Context Contract (`v2.6.0`)**: Enriched `RepoIntelligenceEngine.context()` with `contract_version`, explicit `relationships`, `uncertainties` (`task_uncertainties`, `ambiguous_relationships`, `stale_omitted_count`), and `freshness` (`all_fresh`, `indexed_at_utc`).
- **Agent Skill (`skills/graphlox/SKILL.md`)**: Updated with all 12 tools, 5-level evidence interpretation, ambiguity handling, provenance checks, token budgeting, and sync lifecycle.
- **8 Deterministic Agent Workflow Integration Tests**: Verified in `tests/unit/product/test_v26_agent_interoperability.py` with zero live LLM calls.
- Deliverables: `V26_MCP_ARCHITECTURE.md`, `V26_AGENT_COMPATIBILITY.md`, `V26_CONTEXT_CONTRACT.md`, `V26_CLI_INSTALLATION_VALIDATION.md`, `V26_AGENT_SKILL_VALIDATION.md`, `V26_INTEGRATION_TESTS.md`.

---

## 6. Complete Architecture Diagram

```mermaid
flowchart TD
    A["Polyglot Repository"] --> B["RepoDiscovery (gitignore, manifests, sensitive-file filter)"]
    B --> C["LanguageAdapterRegistry (Python AST + Tree-sitter recovery; 13 Structural+ adapters)"]
    C --> D["CrossFileResolver (5-level EvidenceType, multi-evidence folding)"]
    D --> E["RepoGraphStore (SQLite WAL + atomic swap + JSON migration)"]
    E --> F["Lazy SQLite Query Layer (status, node, neighbors, callers, callees, importers)"]
    E --> G["RepoIntelligenceEngine (TaskSpec, Traversal Policies, Tiktoken Budget, Secret Redaction)"]
    F --> H["CLI (graphlox repo) & MCP JSON-RPC 2.0 Server (12 tools)"]
    G --> H
    H --> I["Any AI Coding Agent (Model-Agnostic Context Contract v2.6.0)"]
```

---

## 7. Graph Schema (`2.0.0`) & Storage Architecture (`sqlite-v1`)

- **Schema**: `2.0.0` (unchanged, 100% backward compatible). Deterministic line-independent SHA-256 node IDs, 20 `NodeKind`s, 19 `EdgeKind`s, 5 `EvidenceType`s (`EXTRACTED`, `RESOLVED`, `INFERRED`, `AMBIGUOUS`, `UNRESOLVED`), lossless multi-evidence edge folding.
- **Storage**: Normalized SQLite tables (`meta`, `files`, `nodes`, `edges`) with 7 secondary indexes, WAL mode, atomic temp-file replacement, and automatic legacy JSON migration.

---

## 8. Before-and-After Performance Comparison (v2.3 vs v2.4–v2.6)

| Repository | Metric | v2.3 (Pretty JSON) | v2.4–v2.6 (SQLite + Lazy) | Change |
|---|---|---:|---:|---:|
| **`psf/requests`** (`75` files, `835` nodes) | Peak RSS | `129.4 MB` | **`119.5 MB`** | `-7.7%` |
| | Storage Size | `1.90 MB` | **`1.37 MB`** | `-27.9%` |
| | Warm No-Op Sync | `39.6 ms` | **`16.8 ms`** | **`2.36×` faster** |
| **`pylint-dev/pylint`** (`1,455` files, `10,100` nodes) | Peak RSS | `375.1 MB` | **`140.6 MB`** | **`-62.5%`** |
| | Storage Size | `25.80 MB` | **`15.16 MB`** | **`-41.2%`** |
| | Warm No-Op Sync | `1,022.4 ms` | **`334.8 ms`** | **`3.05×` faster** |
| **`django/django`** (`2,989` files, `48,865` nodes, `176,836` edges) | **Peak RSS** | `1,327.1 MB` | **`343.6 MB`** | **`-74.1%` (`3.86×` lower)** |
| | **Storage Size** | `128.10 MB` | **`89.76 MB`** | **`-29.9%`** |
| | **Warm No-Op Sync** | `3,742.4 ms` | **`1,208.9 ms`** | **`3.10×` faster** |
| | **Cold Lazy Status** | `~10,991 ms` | **`280.73 ms`** | **`39.2×` faster** |
| | **Cold Lazy Node+Neighbors** | `~10,991 ms` | **`8.89 ms`** | **`1,236×` faster** |

---

## 9. Security, Retrieval, MCP Compatibility & Frozen Research Integrity

- **Security**: All 4 v2.3 controls (`DEF-01`–`DEF-04`) preserved and verified; no code execution during indexing; secret redaction active on all rendered snippets; strict MCP argument bounds; repo-root path confinement enforced.
- **Retrieval**: Strict `tokens_used <= token_budget`, `100%` exact disk-verified line provenance, explicit `uncertainties` & `freshness`, and improved multi-language `NodeKind.TEST` discovery.
- **MCP Compatibility**: Standard JSON-RPC 2.0 stdio transport **VERIFIED PASS** via real subprocess harness; Claude Code, Cursor, and VS Code live IDE runs **BLOCKED** (binaries not installed on host).
- **Test Results**: **`221 / 221` offline unit & integration tests PASSED** (`0` failures, `0` skipped — 211 v2.3 + 4 v2.4 SQLite + 4 v2.5 polyglot + 2 v2.6 MCP/CLI/8-workflow suites).
- **Frozen Research Integrity**: **`11 / 11` protected checksums EXACT MATCH**; zero modifications to ADCO v1.1, ADCO v1.2.1, Spec 37, Phase 4 manifests/splits, or historical artifacts; zero product imports in frozen namespaces.

---

## 10. Remaining Limitations & Production-Readiness Assessment

1. **Non-Python Tree-Sitter Grammars**: Only `tree-sitter-python` is installed offline; the other 13 languages use Structural+ adapters rather than full Tree-sitter ASTs.
2. **External IDE Live Tests**: Claude Code, Cursor, and VS Code were unavailable on this host (`BLOCKED`); stdio MCP protocol conformance is verified via subprocess harness.
3. **Readiness Assessment**: **`PRODUCTION CANDIDATE`** for local Python-first and polyglot CLI/MCP repository intelligence workflows. Upgrading to **`PRODUCTION READY`** requires live verification in target IDE MCP hosts and optional Tree-sitter grammar packs for Tier-1 non-Python languages (TS/JS, Go, Rust, Java).
