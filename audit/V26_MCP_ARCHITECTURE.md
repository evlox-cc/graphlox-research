# GraphLox v2.6 — MCP Architecture Report

**Date**: 2026-12-27  
**Module**: `src/graphlox/product/mcp_server.py` (`ProductMCPServer`, `REPO_INTEL_VERSION = "2.6.0-repo-intel"`)

---

## 1. Protocol & Transport Architecture

- **Protocol**: Standard MCP JSON-RPC 2.0 (`protocolVersion = "2024-11-05"`), zero external SDK dependencies.
- **Lifecycle Methods**: `initialize`, `notifications/initialized` (no-reply notification per MCP spec), `ping`, `tools/list`, `tools/call`.
- **Transport**: Line-delimited JSON-RPC 2.0 over stdio (`graphlox repo mcp --root <path>`), verified end-to-end via real subprocess invocation in `test_v26_agent_interoperability.py`.
- **Concurrency & Safety**: Thread-safe `RLock` in `RepoIntelligenceEngine`, WAL multi-reader SQLite backend, advisory `fcntl` sync locks, and strict input bounds (`_req_str <= 8192`, `_bounded_int` on `token_budget`, `top_k`, `max_depth`, `surrounding_lines`, `max_neighbors`).

---

## 2. Complete 12-Tool MCP Surface

| Tool | Category | Purpose |
|---|---|---|
| `graphlox_status` | Lifecycle | Lazy SQLite status, language counts, storage bytes, integrity check |
| `graphlox_sync` *(new in v2.6)* | Lifecycle | Incremental (or `force_full`) graph synchronization after code edits |
| `graphlox_query` | Discovery | Ranked structural node search |
| `graphlox_context` | Context | Model-agnostic Context Contract v2.6.0 delivery within strict token budget |
| `graphlox_get_node` | Inspection | O(log N) lazy lookup by ID, qualified name, file path, or symbol |
| `graphlox_get_neighbors` | Inspection | Policy-filtered bounded incoming/outgoing relationships |
| `graphlox_callers` | Dependency | Incoming `CALLS` / `INDIRECT_CALL` / `INSTANTIATES` |
| `graphlox_callees` | Dependency | Outgoing `CALLS` / `INDIRECT_CALL` / `INSTANTIATES` |
| `graphlox_importers` | Dependency | Incoming `IMPORTS` / `IMPORTS_FROM` / `RE_EXPORTS` |
| `graphlox_tests` | Testing | Linked test files and `NodeKind.TEST` declarations |
| `graphlox_path` | Multi-hop | Shortest dependency chain between two nodes |
| `graphlox_affected` | Impact | Transitive reverse impact analysis before editing |
