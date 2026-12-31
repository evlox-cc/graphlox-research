# Graphify vs. GraphLox — Architectural Comparison & Adoption Analysis

**Date**: 2026-12-27  
**Graphify Reference Examined**: `Graphify-Labs/graphify` (`graphifyy` `v0.9.130`, commit `27692ddcecec0e183315329e8f418a7c1ff62244`, verified via prior source-level audits in `research/11_graphify_architecture_audit.md` and `audit/GRAPHIFY_IMPLEMENTATION_STUDY.md`; live upstream clone is not mounted on this host, so zero unverified claims are made).  
**GraphLox Version Compared**: `v2.6.0-repo-intel` → target `v2.7.0-hybrid`.

---

## 1. Side-by-Side Architectural Matrix

| Area | Graphify (`v0.9.130`, `27692ddc`) | GraphLox (`v2.6`) | Key Architectural Takeaway |
|---|---|---|---|
| **Repository parsing** | `detect.py` (3.5K LOC) + 25+ `tree-sitter-*` wheels across 40+ formats | `discovery_repo.py` + Python `ast` + `tree-sitter-python` error recovery + 13 Structural+ adapters | Graphify has broader native Tree-sitter grammar coverage; GraphLox is lighter/zero-wheel-bloat for Python+13 langs. |
| **AST intelligence** | Declarative `LanguageConfig` (`extractors/models.py`) + per-language AST handlers | Full Python 3.12 `ast` + Tree-sitter CST recovery; structural+ for 13 langs | GraphLox Python AST is already solid (`36K–48K` nodes on Django, `0` integrity errors). |
| **Graph construction** | `build.py` (NetworkX `nx.Graph`/`MultiGraph`), Leiden/Louvain community clusters | Typed versioned `RepoGraph` (`schema 2.0.0`), 20 `NodeKind`s, 19 `EdgeKind`s | GraphLox has stricter schema typing and referential integrity validation. |
| **Relationship resolution** | `resolution.py` (6.7K LOC monolith); cross-checks `callers` with `rg` (`terse.py:13-18`) because graph edges under-report dynamic calls | Modular `resolver.py` (599 LOC) resolving imports, re-exports, calls, inheritance, overrides, routes, tests | **Critical lesson from Graphify `terse.py:13-18`**: static graphs ALWAYS under-report dynamic/lexical references — lexical full-text search MUST complement the graph! |
| **Cross-file intelligence** | `affected.py`, `shortest_path`, `_complete_induced_edges_indexed`, hub-degree transit blocking (`hub_threshold` at p99 degree, min 50) | `traversal.py` (`affected_nodes`, `shortest_path`, `TASK_TRAVERSAL_POLICIES`), **missing hub-degree damping in `context()`** | **Adopt hub-degree damping** (`1 / log2(2 + degree)`) so hub classes like Django `Model` / `QuerySet` don't flood expansion! |
| **Incremental indexing** | `cache.py` + `watch.py` (5.4K LOC) with dependency-partner widening | `sync.py` with content-hash caching, manifest fingerprint, dependency widening (`18/18` == clean rebuild) | GraphLox `sync.py` is cleaner and formally verified (`18/18` exact equivalence). |
| **Retrieval strategy** | `serve.py:_score_query` uses **`_trigram_candidates` + `_compute_idf`** + multi-tier exact/prefix/token scoring, fixed BFS/DFS | `repo_intel.py::query()` used **unweighted set overlap with ZERO IDF** and NO body text! | **Major gap in GraphLox v2.6**: even Graphify uses IDF + candidate pre-filtering (`_trigram_candidates`)! GraphLox v2.7 must go further with **full-body + symbol + path + literal BM25F** + inverted index. |
| **Context generation** | `serve.py:_subgraph_to_text` orders **file-first by best node score**, then hop distance; approximates budget via `char_budget = token_budget * 3` and can overshoot `4–6×` | Exact `TiktokenTokenizer` (`100%` budget compliance), disk-verified verbatim source + SHA-256 freshness, **but** scatters fragmented 14.8-line snippets with 7-line banners | **Adopt file-first grouping** from Graphify's `_subgraph_to_text`, while **keeping GraphLox's vastly superior exact `TiktokenTokenizer`, verbatim disk provenance, and SHA-256 freshness**! |
| **Storage & Performance** | `graphify-out/graph.json` (`nx.node_link_graph` full JSON load) | Normalized indexed SQLite WAL (`sqlite-v1`, `343.6 MB` RSS on Django, `8.9 ms` lazy lookups) | GraphLox v2.4 SQLite storage is far more memory- and query-efficient than Graphify's NetworkX JSON! |
| **Evidence tracking** | 3-level (`EXTRACTED`, `INFERRED`, `AMBIGUOUS`); `reflect.py` learning overlay is display-only | 5-level (`EXTRACTED`, `RESOLVED`, `INFERRED`, `AMBIGUOUS`, `UNRESOLVED`) with multi-evidence folding — **but unused in v2.6 ranking!** | **Activate GraphLox's 5-level evidence model inside v2.7 ranking** so `RESOLVED`/`EXTRACTED` dependencies boost confidence while `AMBIGUOUS`/`UNRESOLVED` are downweighted and surfaced transparently! |

---

## 2. Explicit Adopt / Reject Decisions for GraphLox v2.7

### Adopt & Improve
1. **IDF + Inverted Candidate Pre-Filtering** (inspired by Graphify's `_compute_idf` / `_trigram_candidates`, upgraded to full **field-aware Okapi BM25F** over source bodies + symbol names + qualified names + paths + literals stored in SQLite FTS5 / inverted index).
2. **Lexical + Structural Complementarity** (confirming Graphify's `terse.py` lesson that pure static edges miss dynamic calls/string behaviors).
3. **Hub-Degree Damping in Graph Expansion** (inspired by Graphify's `hub_threshold`, using smooth `1 / log2(2 + degree)` damping + edge-evidence weighting).
4. **File-Coherent Context Grouping** (inspired by Graphify's file-first ordering in `_subgraph_to_text`, upgraded with **contiguous span merging**, **file import headers**, and **enclosing class headers** so coding models get patch-ready code blocks).

### Explicitly Reject (Preserve GraphLox's Advantages)
1. **Reject NetworkX `graph.json` persistence**: keep GraphLox's v2.4 normalized SQLite WAL backend.
2. **Reject `char_budget = token_budget * 3` post-hoc truncation (4–6× overshoot)**: keep GraphLox's exact `TiktokenTokenizer` strict budget enforcement.
3. **Reject node/edge metadata-only output without verbatim source**: keep GraphLox's exact disk-verified line-numbered source grounding and SHA-256 freshness checks.
4. **Reject LLM-in-the-loop indexing / MinHash dedup**: keep GraphLox 100% local, deterministic, and zero-LLM-cost at index/retrieval time.
