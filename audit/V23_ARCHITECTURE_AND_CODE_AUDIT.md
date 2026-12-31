# GraphLox v2.3 — Phase 1 Architecture & Code Audit

**Date**: 2026-12-27  
**Inspected Modules**: All 16 files under `src/graphlox/product/`, `src/graphlox/cli.py`, and `skills/graphlox/SKILL.md`.

## Confirmed Defects Discovered & Fixed

| ID | Severity | File & Function | Reproduction | Root Cause | Status |
|---|---|---|---|---|---|
| **DEF-01** | **HIGH (Security)** | `repo_intel.py::_extract_verified_snippet()` & `discovery_repo.py::discover()` | Indexing a repo containing `.env` or embedded API keys (`sk-ant-...`) returned raw secrets in `rendered_context`. | No secret redaction filter on returned snippets and no sensitive filename/extension exclusion list. | **FIXED** (`security.py::redact_secrets`, `is_sensitive_file`) |
| **DEF-02** | **MEDIUM (Security/DoS)** | `mcp_server.py::call_tool()` | Passing `token_budget=-100`, `top_k=-5`, or `max_depth=999` executed unchecked (negative `top_k` sliced Python list backwards!). | Missing bounds validation on MCP integer/string arguments. | **FIXED** (`_req_str`, `_bounded_int` strict bounds) |
| **DEF-03** | **MEDIUM (Reliability)** | `repo_intel.py::status()` | Corrupting `.graphlox/repo_graph.json` caused `status()` to crash with unhandled `JSONDecodeError`. | `_ensure_graph()` propagated parse exceptions without structured corruption reporting. | **FIXED** (returns `corrupted: True, integrity_ok: False`) |
| **DEF-04** | **MEDIUM (Security)** | `repo_intel.py::_extract_verified_snippet()` & `context_builder.py::build_block()` | A tampered graph node with `file_path="../../etc/passwd"` could escape `repo_root`. | Missing `disk_path.relative_to(self._root)` boundary assertion. | **FIXED** (strict `relative_to` boundary check) |

## Architectural Observations (Non-Blocking)
- `TaskAwareRetrievalEngine` (Python `CodeGraph`-backed) and `RepoIntelligenceEngine` (polyglot `RepoGraph`-backed) coexist cleanly without conflict, though unifying their inverted BM25/literal indexes over `RepoGraph` is a future consolidation opportunity.
- `RepoGraphStore` writes pretty-printed JSON (`indent=2`), which is clean and auditable up to ~20K nodes (`25.8 MB` for `pylint`) but reaches `128 MB` on `django/django` (`48.9K` nodes); compact JSON or SQLite storage is recommended for >50K-node repos.
