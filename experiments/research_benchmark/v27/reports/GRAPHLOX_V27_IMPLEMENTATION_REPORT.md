# GraphLox v2.7 — Implementation Report

**Date**: 2026-12-27  
**Version**: `2.7.0-hybrid`  
**Isolated Package**: `src/graphlox/product/v27/`  
**Protected Checksums (Checkpoints 2 & 3)**: `11 / 11 EXACT MATCH`

---

## 1. New & Updated Modules

| File | Purpose | Isolation / Compatibility |
|---|---|---|
| `src/graphlox/product/v27/__init__.py` | Public v2.7 package exports | Isolated under `product/v27/` |
| `src/graphlox/product/v27/lexical_index.py` | Code-aware tokenizer, filtered literal extractor, structurally-aligned indexing units, packed SQLite `hybrid_lexical.sqlite` inverted postings (`struct <IHHHH`), cached unit-length table, exact O(postings) Okapi BM25F | Zero external deps; WAL mode; atomic replace |
| `src/graphlox/product/v27/hybrid_ranking.py` | Evidence-weighted (`RESOLVED > EXTRACTED > INFERRED > AMBIGUOUS`), hub-damped (`1/log2(2+deg)`), bounded 1-hop lazy SQLite graph expansion + contextual test relevance + full explainable score breakdown | Never promotes `AMBIGUOUS` to confirmed |
| `src/graphlox/product/v27/context_packer.py` | File-coherent grouping, `±10`-line span expansion, `gap<=12` contiguous merging, enclosing class headers, verbatim file imports, compact 2-line provenance headers, adaptive diversity caps, exact `TiktokenTokenizer` budget enforcement, live SHA-256 freshness, `redact_secrets()`, repo-root confinement | Context Contract `2.6.0` compatible |
| `src/graphlox/product/v27/engine.py` | `HybridRepoIntelligenceEngine` (`v2.7.0-hybrid`) + `HybridConfig` ablation toggles + lazy SQLite queries (`_graph is None` during cold `context()`) | Preserves `RepoIntelligenceEngine` (`v2.6`) untouched |
| `src/graphlox/cli.py` | Added optional `--engine v26\|v27` flag to `graphlox repo` (defaults to `v26`) | 100% backward compatible |
| `src/graphlox/product/mcp_server.py` | Added optional `engine_version="v26"\|"v27"` to `ProductMCPServer` (defaults to `"v26"`) | 100% backward compatible |
| `tests/unit/product/test_v27_hybrid_engine.py` | Comprehensive 20-dimension unit, edge-case, security, laziness, CLI, MCP, and v2.6 isolation test suite | `4` comprehensive test suites added |

---

## 2. Offline Unit & Regression Test Verification

- Command: `.venv/bin/pytest tests/unit/ -q --tb=short`
- Result: **`225 / 225 PASSED`** in `27s` (`0` failed, `0` skipped — all `221` existing v2.3–v2.6 tests + `4` new v2.7 test suites covering all 20 required verification dimensions).
- Frozen research isolation: `0` imports of `graphlox.product` in frozen namespaces; `11 / 11` protected checksums exact match.
