# GraphLox v2.7 — Final Autonomous Research & Engineering Report

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Systems Compared**: **A. Independent BM25 Baseline** vs **B. Frozen GraphLox v2.6** vs **C. New GraphLox v2.7 (`2.7.0-hybrid`)**  
**Protected Research Checksums**: **`11 / 11 EXACT MATCH`** across all 4 verification checkpoints (pre-audit, post-implementation, post-testing, post-benchmark).

---

## 1. Original Problem Statement

In Phase 1 (`100` retrieval runs) and Phase 6 (`20` model evaluations on `qwen2.5-coder:7b`), unmodified **GraphLox v2.6** lost substantially to an independent body-text BM25 baseline across `1K–8K` token budgets (`25.3%` vs `37.3%` file recall at 4K; `0.116` vs `0.279` F1; `6.6%` vs `19.2%` symbol recall; `0/10` vs `4/10` applied patches; `960–1,005 ms` vs `197–207 ms` query latency).

---

## 2. Verified Root Causes in GraphLox v2.6

Forensic failure decomposition (`v26_forensic_audit_data.json`) across all `27` gold files in the `10` frozen Django tasks established six confirmed root causes and disproved one hypothesized cause:
1. **`RC-01` (Critical — Confirmed)**: Score saturation at `1.08` + zero IDF + alphabetical `file_path` tie-breaking in `RepoIntelligenceEngine.query()` caused **`21 / 27` (`77.8%`)** of gold-file misses at 2K (`35,701 / 35,915` nodes matched on `django-11138`; `django/contrib/*` and `django/core/*` beat `django/db/*` alphabetically!).
2. **`RC-02` (Critical — Confirmed)**: Zero source-body or string-literal indexing in `RepoIntelligenceEngine`; `FilteredLiteralIndex` was disconnected on the legacy Python-only `CodeGraph`.
3. **`RC-03` (High — Confirmed)**: Unweighted, hub-unbounded 1-hop graph expansion from only the corrupted top-6 seeds, ignoring GraphLox's 5-level `EvidenceType` and `confidence`.
4. **`RC-04` (High — Confirmed)**: Fragmented `14.8`-line average snippets (vs BM25's `54.2` lines) with repeated 7-line banners and missing file imports / enclosing class headers.
5. **`RC-05` (High — Confirmed)**: Unindexed O(N) Python loop calling regex `split_identifier()` >100K times per query accounted for **`96.7%`** of v2.6 latency (`792–1,309 ms` of `819–1,354 ms`).
6. **`RC-06` (Medium — Confirmed)**: Greedy per-snippet packing scattered 2K budgets across `4.5` files (`8.5` at 4K).
7. **`NC-01` (Disproved Non-Cause)**: Global test-file over-representation was NOT the root cause (`29.3%` test-file share at 2K in v2.6 vs `35.8%` in BM25).

---

## 3. Architectural Changes Implemented in GraphLox v2.7 (`src/graphlox/product/v27/`)

Preserving GraphLox v2.6 (`repo_intel.py`) and all frozen research artifacts completely untouched, v2.7 introduces an isolated hybrid engine (`HybridRepoIntelligenceEngine`, `2.7.0-hybrid`):
- **`v27/lexical_index.py`**: Structurally-aligned SQLite packed inverted postings store (`hybrid_lexical.sqlite`) indexing symbol names/signatures, paths, full source bodies (sub-chunking long spans + covering module-level gaps), and filtered high-signal literals via exact **Okapi BM25F** (`O(postings)` query with cached unit lengths).
- **`v27/hybrid_ranking.py`**: Lazy SQLite 1-hop graph expansion triggered only from high-confidence lexical seeds, weighted by GraphLox's 5-level `EvidenceType` (`RESOLVED > EXTRACTED > INFERRED > AMBIGUOUS`), `confidence`, edge kind, and smooth hub damping (`1 / log2(2 + in_degree)`), plus contextual test-file relevance and full per-candidate diagnostic traces.
- **`v27/context_packer.py`**: File-coherent grouping, `±10`-line expansion, `gap<=12` contiguous span merging, compact 2-line provenance headers, verbatim file imports, enclosing class headers, adaptive diversity caps, exact `TiktokenTokenizer` budget enforcement, live SHA-256 freshness, `redact_secrets()`, and repo-root confinement.
- **CLI & MCP Integration**: Optional `--engine v26|v27` on `graphlox repo` and `engine_version="v26"|"v27"` on `ProductMCPServer` (defaulting to `v26` for 100% backward compatibility).

---

## 4. Complete Experimental Evidence Summary

### A. 150-Run Retrieval Comparison (`10` Frozen Django Tasks × `3` Systems × `5` Budgets — Blind First Shot, Zero Tuning)

| Budget | File Recall (BM25 / v2.6 / **v2.7**) | File F1 (BM25 / v2.6 / **v2.7**) | Sym Recall (BM25 / v2.6 / **v2.7**) | Irrel Files (BM25 / v2.6 / **v2.7**) |
|---:|---|---|---|---|
| **500** | `3.3%` / `8.3%` / **`23.3%`** | `0.050` / `0.100` / **`0.317`** | `4.0%` / `2.0%` / **`19.2%`** | `0.9` / `1.5` / **`0.5`** |
| **1,000** | `22.3%` / `18.3%` / **`28.7%`** | `0.307` / `0.197` / **`0.309`** | `7.8%` / `5.3%` / **`22.5%`** | **`0.7`** / `2.6` / `1.3` |
| **2,000** | `30.3%` / `20.3%` / **`36.2%`** | `0.275` / `0.170` / **`0.317`** | `13.5%` / `5.3%` / **`25.0%`** | **`1.7`** / `4.5` / `2.2` |
| **4,000** | `37.3%` / `25.3%` / **`49.5%`** | `0.279` / `0.116` / **`0.362`** | `19.2%` / `6.6%` / **`31.7%`** | `2.9` / `8.5` / **`2.7`** |
| **8,000** | `46.2%` / `25.3%` / **`54.5%`** | `0.211` / `0.095` / **`0.328`** | `20.0%` / `16.6%` / **`37.1%`** | `6.3` / `11.5` / **`3.8`** |

- **Win/Loss at 4K (F1)**: v2.7 won **`6 / 10`** tasks (`10554`, `11138`, `11333`, `11400`, `12155`, `12406`), tied `2 / 10`, and regressed on `2 / 10` (`11532`, `12325`).
- **Ablation Evidence (`100` runs, exploratory `N=10`)**: At `4,000` tokens, graph expansion improved **every metric** over `v27_no_graph` (`+2.8pp` prec, `+2.5pp` recall, `+0.030` F1, `+2.5pp` sym recall, `-0.5` irrelevant files). At `2,000` tokens, literals (`+5.0pp` recall) and evidence weighting (`+5.0pp` recall) helped significantly, while graph expansion pulled secondary files ahead of primary seeds (`-5.3pp` recall vs `v27_no_graph`).

### B. 30-Run 3-Way Model-Assisted Evaluation (`qwen2.5-coder:7b`, `2,000`-Token Budget, `0` Timeouts)

| Metric | Condition A (`BM25`) | Condition B (`v2.6`) | Condition C (`v2.7`) |
|---|---:|---:|---:|
| Completed Runs / Extracted Patches | `10/10` / `10/10` | `10/10` / `10/10` | `10/10` / `10/10` |
| Structurally Valid Unified Diffs | **`9/10`** | `5/10` | `4/10` (`6` hunk-count mismatches) |
| Applied in Isolated Worktree | **`4/10`** | `0/10` | `2/10` |
| Existing Target Test Suite Passed (`pass_to_pass`*) | **`3/10`** | `0/10` | `2/10` (`11333` + `11532` `157/157 OK`) |

### C. Scalability & Memory (`django/django`, `48,866` Nodes, `176,792` Edges, `52,170` Units)

- **Warm Context Latency (`4K`)**: **`281.1 ms`** (`3.77×` faster than v2.6's `1,059.9 ms`, `16.45 ms` BM25F search!).
- **Cold-Process Query Peak RSS**: **`113.8 MB`** (`11.7×` lower than v2.3's `1,327.1 MB`, with `_graph is None` lazy SQLite execution!).
- **Storage**: `124.94 MB` total (`89.12 MB` graph + `35.82 MB` lexical — smaller than v2.3's `128.1 MB` JSON alone).

---

## 5. Honest Remaining Weaknesses & Next Recommended Steps

1. **Downstream Hunk-Arithmetic Bottleneck on `7B` Models**: `6/10` v2.7 diffs failed strict `@@` hunk counting (vs `1/10` in BM25), partly because richer multi-symbol context triggers larger multi-hunk edits and partly because `# enclosing class` / `...` markers interrupt continuous line counting. **Next step**: emit clean contiguous code blocks without inline `# enclosing class` annotations inside `SOURCE:` and adopt a structured search-and-replace edit interface for coding-agent benchmarks.
2. **Budget-Adaptive Graph Expansion**: Ablations showed graph expansion strongly helps at `>=4K` budgets while competing with primary lexical seeds at tight `<=2K` budgets; making graph expansion weight scale smoothly with `token_budget` is a clean, generalizable future improvement (to be validated on a separate disjoint task split!).
3. **2-Letter English Stopwords**: Adding common 2-letter English prose stopwords (`be`, `by`, `if`, `is`, `in`, `on`, `of`, `to`) will reduce lexical noise on prose-heavy issues like `django__django-12325`.
4. **SWE-bench Held-Out `test_patch` Availability**: Full SWE-bench `fail_to_pass` resolution verification remains **BLOCKED** for these 10 tasks until official held-out `test_patch` diffs are provisioned locally.
5. **Statistical Scope**: `N = 10` Django tasks demonstrates strong architectural progress (`v2.7 >> v2.6` and `v2.7 > BM25` across all 5 retrieval budgets), but does not constitute statistically significant multi-repository proof.

---

## 6. Final Verification Summary

- **Full Offline Test Suite**: `227 / 227 PASSED` (`225` unit tests + `2` patch-pipeline tests, `0` failures).
- **Protected Checksums**: **`11 / 11 EXACT MATCH`** across all 4 checkpoints.
- **Original Benchmarks Preserved**: Phase 1 (`100` runs) and Phase 6 (`20` runs) untouched; zero gold-patch leakage verified.
- **Readiness Assessment**: **`RESEARCH MILESTONE VALIDATED — PRODUCTION CANDIDATE (RETRIEVAL LAYER)`**; not yet `PRODUCTION READY` end-to-end until non-Python Tree-sitter grammars, live IDE MCP hosts, and structured patch interfaces are validated.
