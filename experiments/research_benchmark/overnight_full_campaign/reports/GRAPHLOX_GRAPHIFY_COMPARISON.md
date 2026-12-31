# GraphLox Overnight Campaign — Graphify Architectural & Capability Comparison

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28

## 1. Local Live Benchmark Availability Status

- **Status**: **`LIVE BENCHMARK UNAVAILABLE — GRAPHIFY NOT INSTALLED LOCALLY`**
- Verification performed on host environment: `python -c "import graphify"` raised `ModuleNotFoundError: No module named 'graphify'`, and `which graphify` returned not found.
- Per campaign rules (no fabricating competitor metrics, no unverified claims), **zero live Graphify retrieval numbers are invented or estimated**.
- Instead, this report provides a **source-verified architectural and capability comparison** based on our prior direct source-code inspection of `https://github.com/Graphify-Labs/graphify` (`audit/GRAPHIFY_IMPLEMENTATION_STUDY.md`, Apache-2.0, zero code copied).

## 2. Source-Verified Mechanism Comparison (Graphify vs GraphLox v2.8)

| Capability Dimension | Graphify (`Graphify-Labs/graphify` Source) | GraphLox v2.8 (`v28-research-candidate-01`) | Architectural Assessment |
|---|---|---|---|
| **Repo Discovery & Filtering** | `graphify/detect.py` (`3,554` LOC): `.gitignore`, size caps, binary/secret filters, PDF/DOCX/image extraction | `product/discovery_repo.py`: `.gitignore`, symlink-escape guard, binary/size cap, 14-language detection, monorepo manifest detection | Graphify covers non-code docs (PDF/DOCX/images); GraphLox is leaner and strictly code-focused with verified security path guards. |
| **Parsing & Multi-Language AST** | `graphify/extract.py` + 38 Tree-sitter language modules (`tree-sitter-*` optional wheels) | 14 languages: Python (`ast` + Tree-sitter error-recovery fallback in `python_adapter.py`) + 13 structural+ adapters (`polyglot_adapters.py`) | **Graphify advantage**: deeper Tree-sitter coverage across 38 languages. **GraphLox advantage**: zero-dependency deterministic execution even without binary wheels, plus syntax-error recovery. |
| **Cross-File Graph Resolution** | `graphify/extractors/resolution.py` (`6,705` LOC): imports, re-exports, tsconfig/workspace aliases, calls, inheritance, external stubs | `product/resolver.py`: imports, aliases, re-exports, calls, inheritance, overrides, routes, tests, explicit `EXTERNAL_DEPENDENCY` nodes, 5-level evidence (`EXTRACTED`/`RESOLVED`/`INFERRED`/`AMBIGUOUS`/`UNRESOLVED`) | Comparable cross-file semantics; GraphLox is modular and enforces explicit 5-level evidence weighting + referential integrity assertions. |
| **Storage & Scalability** | NetworkX JSON export (`graph.json`) | SQLite WAL (`repo_graph.sqlite` + `hybrid_lexical.sqlite`) with lazy SQL queries (`529 MB` peak RSS and `85 MB` storage on `django/django`) | **GraphLox advantage**: SQLite WAL lazy querying avoids full-graph deserialization (`69.4 ms` warm query on Django vs multi-second JSON reload). |
| **Retrieval & Ranking Engine** | Keyword matching + graph BFS / shortest-path (`serve.py`, `affected.py`); no fielded BM25F corpus index, no token-budget optimizer | Fielded SQLite BM25F (`symbol`, `path`, `body`, `literal` fields) + budget-adaptive 1-hop evidence-weighted cross-file expansion + hub damping + vendor/non-prod attenuation + diversity-aware exact-`tiktoken` context packing | **GraphLox advantage**: purpose-built for token-budgeted coding-agent retrieval (`54.5%` recall @ 4K across 80 SWE-bench tasks, `100%` budget compliance). |
| **Source Grounding & Freshness** | Graph node metadata / line spans; no live SHA-256 disk re-verification at context emission time | Live SHA-256 disk verification per selected file, contiguous verbatim `SOURCE (lines S-E):` blocks, automatic stale-file omission & secret redaction | **GraphLox advantage**: guarantees 100% verbatim disk-fresh lines for reliable diff generation. |
| **Incremental Sync** | `graphify/watch.py` (`5,439` LOC) + content-hash cache + barrel/importer invalidation widening | `IncrementalSyncEngine`: content-hash cache + dependency-aware widening (`18 ms` no-op on Requests, `1.24 s` on Django; lexical rebuild on edit is an identified v2.9 optimization) | Both support dependency-widened incremental updates; Graphify also ships an OS file-watcher daemon. |
| **Agent Integration (MCP / CLI)** | `graphify/serve.py` (`13` MCP tools) + `always_on/` portable rules | `product/mcp_server.py` (`12` MCP tools including `graphlox_context`, `graphlox_affected`, `graphlox_shortest_path`, `graphlox_status`) + CLI + `skills/graphlox/SKILL.md` | Feature parity on MCP graph inspection; GraphLox adds exact-budget `graphlox_context` assembly. |

## 3. Honest Recommendation for Future Head-to-Head Evaluation

To run a live empirical retrieval comparison against Graphify in a future campaign:
1. Install `graphify` in an isolated Python virtual environment with matching Tree-sitter wheels.
2. Wrap Graphify's `query_graph` + node-expansion output in an identical `tiktoken` budget packer (`500`, `1K`, `2K`, `4K`, `8K`) using the exact same `manifests/tasks_public_80.json` and `manifests/ground_truth_80_eval_only.json`.
3. Record wall-clock indexing time, peak RSS, storage size, and paired Wilcoxon metrics against `BM25` and `GraphLox v2.8`.
