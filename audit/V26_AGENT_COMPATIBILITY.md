# GraphLox v2.6 — Honest AI Agent Compatibility Matrix

**Date**: 2026-12-27

| Agent / Client | Environment Status | Validation Method | Compatibility Status |
|---|---|---|---|
| **Standard MCP JSON-RPC 2.0 (stdio subprocess)** | Available (local Python 3.12) | Automated end-to-end subprocess harness (`test_v26_agent_interoperability.py`) | **VERIFIED PASS** |
| **In-Process Python / CLI Agent Integration** | Available (`graphlox repo ...`) | Automated 8-workflow & 7-CLI-command integration tests | **VERIFIED PASS** |
| **Claude Code (`claude`)** | `NOT_INSTALLED` on host | Protocol compatible (`2024-11-05` stdio); live IDE run not executed | **BLOCKED (client unavailable)** |
| **Cursor (`cursor`)** | `NOT_INSTALLED` on host | Protocol compatible (`2024-11-05` stdio); live IDE run not executed | **BLOCKED (client unavailable)** |
| **VS Code MCP (`code`)** | `NOT_INSTALLED` on host | Protocol compatible (`2024-11-05` stdio); live IDE run not executed | **BLOCKED (client unavailable)** |

*No compatibility is claimed for external IDE hosts without live execution evidence; protocol conformance is verified at the JSON-RPC 2.0 stdio transport layer.*
