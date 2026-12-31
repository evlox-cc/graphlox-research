# GraphLox v2.3 — Release Baseline Report

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox`  
**Branch / HEAD**: `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Baseline Version**: `v2.3.0-reliability-baseline` (hardened from `v2.2.0-repo-intel`)  
**Status**: **ESTABLISHED & VERIFIED**

---

## 1. Exact Test Results (Independent Re-Verification)

Command: `.venv/bin/pytest tests/unit/ -q --tb=short`

- **Result**: **`211 passed`** in `23s` (`0` failed, `0` skipped, `0` errors).
- **Incremental Sync Equivalence**: `18 / 18` mutation scenarios pass strict `incremental_graph == clean_rebuild_graph` equivalence in `tests/unit/product/test_v23_reliability_audit.py`.
- **Frozen Research Isolation & Checksums**: `11 / 11` protected research artifact SHA-256 checksums match identically; `0` imports of `graphlox.product` inside frozen namespaces (`adco_v11`, `adco_v121`, `live_eval`).

---

## 2. Security Verification (DEF-01 through DEF-04)

| Defect ID | Control | Location | Verification |
|---|---|---|---|
| **DEF-01** | Sensitive file exclusion (`.env*`, `.pem`, `.key`, `.npmrc`, `.pypirc`, `credentials.json`, `id_rsa`) & inline secret redaction | `src/graphlox/product/security.py`, `discovery_repo.py`, `repo_intel.py` | **VERIFIED** (`test_v23_reliability_audit.py`) |
| **DEF-02** | Strict MCP argument bounds (`_req_str` non-empty `<= 8192`, `_bounded_int` for `token_budget`, `top_k`, `max_depth`, `surrounding_lines`, `max_neighbors`) | `src/graphlox/product/mcp_server.py` | **VERIFIED** (`test_v23_reliability_audit.py`) |
| **DEF-03** | Corrupted `.graphlox/repo_graph.json` structured handling in `status()` and automatic full-rebuild recovery in `sync()` | `src/graphlox/product/repo_intel.py`, `sync.py` | **VERIFIED** (`test_v23_reliability_audit.py`) |
| **DEF-04** | Explicit repository-root path confinement (`disk_path.relative_to(self._root)`) on snippet reads | `src/graphlox/product/repo_intel.py`, `context_builder.py` | **VERIFIED** (`test_v23_reliability_audit.py`) |

---

## 3. Architecture State at v2.3 Baseline

Isolated under `src/graphlox/product/`:
- `graph_model.py`: Schema `2.0.0`, deterministic line-independent SHA-256 node IDs, 5-level `EvidenceType`, multi-evidence edge folding, `validate_integrity()`.
- `discovery_repo.py`: `.gitignore`-aware polyglot discovery, manifest detection, symlink escape prevention, sensitive-file exclusion.
- `parsers/`: Full Python `ast` adapter (`python_adapter.py`) + structural adapters for 13 languages (`polyglot_adapters.py`).
- `resolver.py`: Cross-file import, alias, re-export, call, inheritance, interface, override, instantiation, test, and route resolution.
- `storage.py`: Atomic lock-safe pretty-printed JSON (`indent=2`) persistence (`.graphlox/repo_graph.json`).
- `sync.py`: Content-hash cached incremental indexing with dependency-aware invalidation widening and full-rebuild fallback.
- `traversal.py`, `discovery.py`, `expansion.py`, `ranking.py`, `literal_index.py`, `context_builder.py`, `engine.py`, `repo_intel.py`: Task-aware retrieval, diversity-aware token budgeting, exact disk provenance.
- `mcp_server.py`: 11 JSON-RPC 2.0 MCP tools with strict argument validation.
- `skills/graphlox/SKILL.md`: Model-agnostic agent skill.

---

## 4. Performance Baseline (v2.3)

| Repository | Files | Nodes | Edges | Cold Index | Warm Sync | Storage | Query | Context | Peak RSS | Integrity Errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `psf/requests` | 75 | 835 | 2,701 | 245.9 ms | 39.6 ms | 1.9 MB | 13.1 ms | 45.9 ms | 129.4 MB | 0 |
| `pylint-dev/pylint` | 2,192 | 12,321 | 32,154 | 2,189.8 ms | 1,022.4 ms | 25.8 MB | 241.3 ms | 248.9 ms | 375.1 MB | 0 |
| `django/django` | 2,989 | 48,865 | 176,836 | 12,280.4 ms | 3,742.4 ms | 128.1 MB | 934.7 ms | 982.0 ms | 1,327.1 MB | 0 |

---

## 5. Known Limitations Carried into v2.4–v2.6

1. **Storage & Memory (v2.4 target)**: Pretty-printed JSON reaches `128.1 MB` on `django/django` (`~1.33 GB` peak RSS); full-graph JSON deserialization dominates warm load latency.
2. **Polyglot Parsing Depth (v2.5 target)**: 13 non-Python languages use lightweight structural adapters rather than AST/Tree-sitter parsers; `tree-sitter==0.27.0` and `tree-sitter-python==0.25.0` are installed in `.venv`.
3. **External IDE MCP Clients (v2.6 target)**: Protocol-level JSON-RPC 2.0 verified; live IDE clients (Claude Code, Cursor, VS Code) remain to be audited/verified where available or explicitly marked `BLOCKED`.
