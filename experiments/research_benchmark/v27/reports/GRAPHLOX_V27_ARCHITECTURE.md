# GraphLox v2.7 — Hybrid Repository Intelligence & Retrieval Architecture

**Date**: 2026-12-27  
**Engine Version**: `2.7.0-hybrid` (`src/graphlox/product/v27/`)  
**Isolation Guarantee**: `RepoIntelligenceEngine` (`v2.6.0-repo-intel`) remains 100% unmodified and independently executable; frozen ADCO v1.1 / v1.2.1 / Spec 37 namespaces remain 100% untouched.

---

## 1. Architectural Overview & Data Flow

```mermaid
flowchart TD
    Q["Task Description"] --> TU["TaskUnderstandingEngine (TaskSpec + Explicit Code Terms)"]
    Q --> LEX["HybridLexicalStore (SQLite packed inverted postings: BM25F over body + symbol + path + literals)"]
    TU --> LEX
    LEX -->|"Top-K normalized lexical seeds + literal hits"| EXP["Evidence-Weighted, Hub-Damped 1-Hop Graph Expander (SQLite RepoGraph edges)"]
    EXP -->|"RESOLVED > EXTRACTED > INFERRED > AMBIGUOUS + 1/log2(2+deg)"| RANK["HybridRanker (Transparent score breakdown + Contextual Test Relevance)"]
    RANK --> PACK["File-Coherent ContextPacker (Span Merging + Imports + Class Header + Compact Provenance)"]
    PACK --> TOK["Exact TiktokenTokenizer Diversity-Aware Budget Enforcement + Secret Redaction"]
    TOK --> OUT["Model-Agnostic Context Contract v2.6.0 (+ v2.7 diagnostic traces)"]
```

---

## 2. Core Components

1. **Structurally-Aligned Field-Aware Lexical & Literal Store (`v27/lexical_index.py`)**:
   - Persisted atomically in `.graphlox/hybrid_lexical.sqlite` (linked by `file_hashes` to `repo_graph.sqlite`, WAL mode).
   - Partitions every indexed file into symbol-aligned `LexicalUnit` spans (`FUNCTION`, `METHOD`, `CONSTRUCTOR`, `PROPERTY`, `CLASS`, `INTERFACE`, `CONSTANT`, `ROUTE`, `TEST`), sub-chunking long spans (`>100` lines) into overlapping `60`-line windows (stride `30`) and covering all module-level lines outside declarations so zero source lines are blind.
   - Extracts four fields per unit without double-counting: `symbol` (`w=2.5, b=0.5`), `path` (`w=2.0, b=0.4`), `body` (`w=1.0, b=0.75`), and filtered high-signal `literals` (`w=2.2, b=0.4` — CLI flags, config keys, env vars, routes, quoted error strings).
   - Stores packed binary posting blobs (`term_postings(term PRIMARY KEY, df, postings BLOB)` using `struct.pack('<IHHHH', unit_id, tf_sym, tf_path, tf_body, tf_lit)`), enabling **single-query `O(postings)` retrieval in `<50 ms`** without loading the repository corpus or full `RepoGraph` into RAM.
   - Exact Okapi BM25F saturation (`k1=1.5`) with exact corpus IDF and explicit code-identifier query weighting (`1.6×` for backticked / CamelCase / snake_case / path-like query tokens; ubiquitous stop-word suppression for non-explicit terms with `df/N > 0.50`).
2. **Evidence-Aware, Hub-Damped Hybrid Ranker (`v27/hybrid_ranking.py`)**:
   - Triggers bounded 1-hop graph expansion (both symbol-level and file-level `CALLS`, `INSTANTIATES`, `OVERRIDES`, `INHERITS`, `IMPLEMENTS`, `IMPORTS_FROM`, `RE_EXPORTS`, `IMPORTS`, `TESTS`) ONLY from high-confidence lexical seeds (`top 8` with `lex_norm >= 0.35`).
   - Queries SQLite `edges` and `nodes` lazily (`O(log N)` indexed lookups).
   - Multiplies every edge by:
     - Evidence factor (`RESOLVED=1.00`, `EXTRACTED=0.90`, `INFERRED=0.55`, `AMBIGUOUS=0.25`, `UNRESOLVED=0.00`).
     - Edge-kind task-policy relevance.
     - Edge `confidence` and smooth hub damping `1 / log2(2 + in_degree)`.
   - Combines `0.72 * lex_norm + 0.28 * graph_score + 0.08 * literal_hit` with contextual test-file handling (`0.72` base factor on non-test tasks unless explicitly requested OR linked via `TESTS`/`CALLS`/`IMPORTS` to a top implementation target).
   - Preserves full explainable provenance (`lex_score`, `graph_score`, `literal_score`, `matched_terms`, `matched_literals`, `graph_evidence`, `evidence_state`).
3. **File-Coherent, Contiguous, Patch-Ready Context Packer (`v27/context_packer.py`)**:
   - Groups ranked units file-first by best file score (with adaptive per-file token share caps so `500–1K` budgets deliver complete patchable windows and `2K–8K` budgets deliver `2–6` coherent files + confirmed dependencies).
   - Expands spans with configurable surrounding context (`default = 10` lines), merges overlapping/adjacent spans (`gap <= 12` lines) into contiguous blocks, prepends compact 2-line file provenance headers (`FILE`, `SHA256`, `FRESH`, `SCORE`, `SYMBOLS`, `REASON`), includes verbatim file imports and enclosing class headers when applicable, enforces repo-root confinement + live SHA-256 freshness + `redact_secrets()`, and guarantees strict `tokens_used <= token_budget` via `TiktokenTokenizer`.
4. **Ablation Switches (`v27/engine.py`)**:
   - `HybridConfig` exposes isolated boolean toggles (`enable_graph_expansion`, `enable_literals`, `enable_evidence_weighting`, `enable_diversity_packing`) for reproducible component ablation experiments without code duplication.
