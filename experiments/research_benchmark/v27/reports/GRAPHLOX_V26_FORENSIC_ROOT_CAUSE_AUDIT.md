# GraphLox v2.6 — Forensic Root-Cause Audit

**Date**: 2026-12-27  
**Audited Engine**: `RepoIntelligenceEngine` (`v2.6.0-repo-intel`, `src/graphlox/product/repo_intel.py`)  
**Empirical Evidence Source**: Phase 1 (`100` retrieval runs), Phase 6 (`20` model runs), and direct per-stage profiling (`experiments/research_benchmark/v27/profiling/v26_forensic_audit_data.json`) across all `10` frozen Django SWE-bench tasks (`27` gold files).  
**Protected Checksums (Checkpoint 1)**: `11 / 11 EXACT MATCH`.

---

## 1. Executive Summary

GraphLox v2.6 lost to independent body-text BM25 across `1K–8K` token budgets (`20.3%` vs `30.3%` file recall at 2K; `25.3%` vs `37.3%` at 4K; `0/10` vs `4/10` applied patches; `960 ms` vs `197 ms` query latency) **not because the underlying `RepoGraph` is poor**, but because `RepoIntelligenceEngine` (`v2.6`) uses a severely under-engineered retrieval and packing layer on top of that graph:

1. **Score saturation + alphabetical tie-breaking + zero IDF (`RC-01`, CRITICAL)**: `21 / 27` (`77.8%`) of gold files at 2K were pushed outside the `top_k=20` seed pool. On `django__django-11138`, `35,701 / 35,915` (`99.4%`) of all nodes matched at least one query token; dozens of irrelevant `django/contrib/*` and `django/core/*` nodes tied at the saturation ceiling `score = 1.08` and sorted *alphabetically* ahead of `1.08`-scoring gold files in `django/db/*` (ranks 21 and 34!).
2. **Zero source-body or string-literal indexing (`RC-02`, CRITICAL)**: `RepoIntelligenceEngine.query()` only matches `n.name`, `n.qualified_name`, and `n.file_path`. It never indexes source code bodies, docstrings, error messages, or config literals (`FilteredLiteralIndex` in `literal_index.py` was only wired to the legacy Python-only `CodeGraph`).
3. **Unweighted, hub-unbounded 1-hop graph expansion from corrupted seeds (`RC-03`, HIGH)**: `repo_intel.py:340-358` expands only the top-6 seeds (already corrupted by `RC-01`), ignores `EvidenceType` (`RESOLVED` vs `INFERRED` vs `AMBIGUOUS`) and `confidence`, and applies no hub-degree damping.
4. **Fragmented `14.8`-line snippets & repeated 7-line metadata banners (`RC-04`, HIGH)**: Average snippet length at 2K was `14.8` lines vs BM25's `54.2` lines (`3.7×` shorter), omitting imports, enclosing class headers, and contiguous context needed by `qwen2.5-coder:7b` to compute valid unified-diff hunks (`4/10` hunk validation failures + `5/10` patch-application failures in Phase 6).
5. **Unindexed O(N) Python loop with repeated regex tokenization (`RC-05`, HIGH)**: `96.7%` of `context()` latency (`792–1,309 ms` of `819–1,354 ms`) is spent scanning 36K–48K nodes in pure Python and calling `split_identifier()` >100,000 times per query.
6. **Verified Non-Cause**: Global test-file over-representation was **disproved** (`29.3%` test-file share at 2K in v2.6 vs `35.8%` in BM25).

---

## 2. Architecture Overview & Full v2.6 Retrieval Execution Trace

```text
Task description
  -> TaskUnderstandingEngine.understand(desc)       [task_understanding/engine.py]  (~1.5–2.6 ms)
     Extracts intent, entities, actions, concepts, search_terms (no IDF filtering)
  -> RepoIntelligenceEngine.query(desc, top_k=20)   [repo_intel.py:173-209]         (~792–1,309 ms = 96.7%)
     Loops over ALL N nodes in RepoGraph (36K–48K on Django):
       ntoks = split_identifier(name) | split_identifier(qname) | split_identifier(file_path)
       overlap = q_terms & ntoks
       score = 0.55*exact + 0.45*min(1.0, len(overlap)/min(4, len(q_terms))) + 0.08*(fn/cls)
     Sorts by (-score, file_path, qualified_name) -> truncates to top_k=20!
  -> 1-Hop Graph Expansion                          [repo_intel.py:340-358]         (<5 ms)
     Takes ONLY ordered_cands[:6]
     Outgoing edges in TASK_TRAVERSAL_POLICIES[policy]: flat score = sc * 0.72
     Incoming edges in TASK_TRAVERSAL_POLICIES[policy]: flat score = sc * 0.65
     Ignores EvidenceType, confidence, edge kind, and hub degree!
  -> Greedy Snippet Packing & Disk Extraction       [repo_intel.py:360-405]         (~22–40 ms)
     For each candidate in sorted order:
       Disk read + SHA-256 freshness + surrounding_lines=3 + redact_secrets
       Renders 7-line metadata banner + line-numbered snippet
       Exact TiktokenTokenizer count <= token_budget
     NO span merging, NO file grouping, NO file import headers, NO enclosing class header.
```

*(Note: `src/graphlox/product/` also contains an older `TaskAwareRetrievalEngine` in `engine.py` / `discovery.py` / `literal_index.py` / `context_builder.py` targeting the legacy Python-only `CodeGraph`. Even that older `discovery.py` only ran BM25 over symbol names/signatures/paths, never source bodies, and was never connected to the polyglot `RepoGraph` / `RepoIntelligenceEngine`.)*

---

## 3. Quantitative Failure Decomposition (`27` Gold Files @ `2,000`-Token Budget)

| Failure Category | Count (`N=27`) | Share | Verified Meaning |
|---|---:|---:|---|
| `INDEXING_FAILURE` | `0` | `0.0%` | All 27 gold files exist in `RepoGraph` |
| `DISCOVERY_FAILURE_ZERO_MATCH` | `0` | `0.0%` | All 27 gold files had `>=1` token overlap |
| **`RANKING_FAILURE_OUTSIDE_TOP20_SEEDS`** | **`21`** | **`77.8%`** | **Gold file buried below rank 20 (ranks 21 to 21,782) by saturation/zero-IDF/no-body** |
| `BUDGET_OR_EXPANSION_TRUNCATION` | `1` | `3.7%` | `django__django-11333`: `django/urls/base.py` ranked #7 in seeds, dropped by budget |
| `EXTRACTION_PARTIAL_OR_WRONG_SPAN` | `2` | `7.4%` | `django-11532` (`message.py`), `django-12325` (`base.py`): right file, missed gold symbol span |
| `HIT_WITH_SYMBOL` | `3` | `11.1%` | Gold file and gold symbol both captured |

### Concrete Smoking-Gun Examples from Benchmark Failures
- **`django__django-10554`** (`QuerySet.union()` ordering bug in `django/db/models/sql/query.py` & `compiler.py`):
  - `query.py` achieved the maximum possible score `1.08`, yet fell to **rank 34** because `django/contrib/admin/filters.py` (`SimpleListFilter.value`), `django/contrib/gis/...`, and `django/core/cache/backends/*.py` (`BaseCache.set`, `DatabaseCache.set`, `DummyCache.set`, `FileBasedCache.set`) all tied at `1.08` on ubiquitous words (`django`, `db`, `backends`, `set`, `value`, `list`) and won the alphabetical tie-breaker (`contrib < core < db`)!
- **`django__django-11138`** (timezone conversion in `django/db/backends/sqlite3/base.py`, `mysql/operations.py`, `oracle/operations.py`, `sqlite3/operations.py`):
  - `35,701 / 35,915` (`99.4%`) nodes matched; `sqlite3/base.py` tied at `1.08` and landed at **rank 21** (1 slot outside `top_k=20`)!
- **`django__django-12155`** (`admindocs` `trim_docstring` bug in `django/contrib/admindocs/utils.py`):
  - BM25 matched body text and docstring literals (`trim_docstring`) in the top 2 files (and passed all 7 existing tests in Phase 6). GraphLox v2.6 ranked `utils.py` at **rank 1,442** (`score=0.4175`) because it never indexed function bodies or literals!

---

## 4. Graph Construction & Expansion Quality Audit

Measured on `django__django-10554` (`RepoGraph` SQLite):
- **Graph richness is strong**: `2,590` files, `36,146` nodes (`8,409` classes, `7,942` methods, `2,141` functions, `12,144` tests), `126,920` edges (`24,440` `calls`, `8,254` `instantiates`, `6,940` `imports`, `6,624` `imports_from`, `4,684` `inherits`, `1,735` `overrides`, `2,868` `tests`), with `40,676` `RESOLVED` and `71,375` `EXTRACTED` edges (`14,869` `INFERRED`).
- **Why expansion failed to help in v2.6**:
  1. Expanding from corrupted seeds (`top 6` alphabetical noise) simply pulled neighbors of `contrib/admin` and `core/cache`!
  2. Flat multipliers (`0.72` / `0.65`) treated `INFERRED`/`AMBIGUOUS` edges identically to `RESOLVED` edges and allowed high-degree hubs (`Model`, `QuerySet`, `Field`) to flood the candidate pool.
  3. Expansion operated only on `seed_node` without leveraging file-level `IMPORTS_FROM` / `TESTS` / enclosing-class `INHERITS` structure when lexical chunks hit inside a file!

---

## 5. Performance & Latency Profile (`django__django-10554` & `11138`)

| Stage | `django-10554` (ms) | `django-11138` (ms) | Share of Warm Query |
|---|---:|---:|---:|
| SQLite full graph load (one-time per cold process) | `3,603.2` | `3,638.3` | One-time load |
| `TaskUnderstandingEngine.understand()` | `1.47` | `2.60` | `0.2%` |
| **`RepoIntelligenceEngine.query()` full 36K-node Python scan** | **`792.1`** | **`1,309.2`** | **`96.7%`** |
| Expansion + disk read + SHA-256 + redaction + `tiktoken` + render | `27.1` | `44.9` | `3.3%` |
| **Total warm `context()`** | **`819.2`** | **`1,354.1`** | **`100%`** |

---

## 6. Root-Cause Classification Matrix & Prioritized Remediation Plan

| ID | Severity | Status | Component | Evidence | Cause | Impact | Proposed v2.7 Correction | Validation |
|---|---|---|---|---|---|---|---|---|
| **RC-01** | **Critical** | **Confirmed** | `repo_intel.py::query()` | `21/27` gold misses; `35,701/35,915` matched; `1.08` alphabetical ties | Unweighted overlap capped at `1.08`, zero IDF, alphabetical tie-break | Destroys precision & recall (`-12%` recall vs BM25 at 4K) | Field-aware Okapi **BM25F** with exact IDF across body, symbol, signature, path, and literal fields | Unit IDF/BM25F tests + 150-run benchmark |
| **RC-02** | **Critical** | **Confirmed** | `repo_intel.py` / `storage.py` | `django-12155` rank `1,442` vs BM25 rank `1`; zero body tokens indexed | Only `name`/`qname`/`file_path` indexed; `LiteralIndex` disconnected | Blind to bodies, docstrings, error messages, CLI/config literals | Index full source body chunks + symbol bodies + filtered high-signal literals in SQLite / inverted index | Literal & body-match unit tests + ablation |
| **RC-03** | **High** | **Confirmed** | `repo_intel.py::context()` | Top-6 seed cap; flat `0.72`/`0.65` multipliers; ignores `EvidenceType` & degree | Corrupted seeds + evidence-blind, hub-unbounded expansion | Adds unrelated files (`8.5` irrel at 4K vs BM25 `2.9`) without lifting gold dependencies | Evidence-weighted (`RESOLVED > EXTRACTED > INFERRED > AMBIGUOUS`), hub-damped (`1/log2(2+deg)`), bounded 1-hop graph boost over strong lexical seeds | Graph expansion & evidence-confidence unit tests + ablation |
| **RC-04** | **High** | **Confirmed** | `repo_intel.py::_extract_verified_snippet()` | `14.8` vs `54.2` avg lines @ 2K; `0/10` applied patches (`4` hunk errors) | Tiny snippets (`±3` lines), 7-line repeated banners, no span merging, no imports/class headers | Model lacks contiguous surrounding lines to write applicable unified diffs | File-grouped, span-merged contiguous context windows (`±8`–`12` lines or enclosing method/class), compact 1-line provenance header + relevant file imports | Span-merging, provenance & Phase 9 model evaluation |
| **RC-05** | **High** | **Confirmed** | `repo_intel.py::query()` | `792–1,309 ms` (`96.7%` of latency) | Unindexed full scan + >100K regex `split_identifier` calls per query | `4.9×` slower than BM25 (`960 ms` vs `197 ms`) | Pre-tokenized SQLite FTS5 / inverted lexical index (`O(postings)` query time) | Latency benchmark across `requests`, `pylint`, `django` |
| **RC-06** | **Medium** | **Confirmed** | `repo_intel.py::context()` | `4.5` files @ 2K vs BM25 `1.7`; `django-11333` rank-7 file dropped | Greedy per-snippet selection scatters budget across weak files | Fragmented multi-file context | File-coherent budget packing (top-ranked files + their confirmed graph neighbors packed with merged contiguous spans & soft per-file diversity cap) | Token-budget & diversity unit tests + ablation |
| **NC-01** | — | **Non-Cause** | Test-file filtering | v2.6 test share `29.3%` < BM25 `35.8%` @ 2K | Global test volume was NOT the cause | Blind test banning would hurt tasks needing test context | Contextual test intelligence: keep tests ranked by BM25F + `TESTS`/`CALLS`/`IMPORTS` links to top implementation targets | Contextual test relevance unit tests |
