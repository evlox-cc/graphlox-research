# GraphLox v3.2.0 — Final Technical Report

**Release:** `GraphLox v3.2.0` (Frozen Candidate)  
**Date:** 2026-12-29  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Integrity:** **48 / 48** SHA-256 checksums verified (`41` prior protected/frozen + `7` frozen `v3.2.0`); **`245 / 245`** offline unit & integration tests passing.

---

## 1. System Architecture Evolution (`v1.1` → `v3.2.0`)

GraphLox evolved across strictly isolated, separately versioned layers while preserving every frozen historical algorithm untouched:

| Layer / Version | Namespace | Core Architectural Contribution | Frozen Integrity |
|---|---|---|---|
| **ADCO v1.1 / v1.2.1** | `src/graphlox/adco_v11/`, `adco_v121/` | Adaptive Dependency-Aware Context Optimization (PPR + submodular objective + tiered rendering + CSR/AST acceleration `26.7×` speedup, byte-for-byte equivalent). | 11/11 protected checksums OK |
| **Product Engine `v2.3–v2.6`** | `src/graphlox/product/` | Polyglot repository discovery (14 languages), SQLite graph persistence, incremental sync, CLI, 11 MCP tools, security/secret redaction. | Untouched |
| **`v2.8` & `v28-CR`** | `product/v28_candidate/`, `v28_coding_reliability/` | `IncrementalLexicalStore` (BM25F + literal index), hybrid graph-lexical ranking, AST drill-down, deterministic verbatim `SEARCH/REPLACE` patch compiler. | 9/9 frozen checksums OK |
| **`v2.9`** | `product/v29_debug/` | `DeltaRepoGraphStore.save_delta()` (`18.6×` faster Django graph persist, `100%` clean-rebuild equivalence) + `BalancedCodingContextPacker`. | 6/6 frozen checksums OK |
| **`v3.0`** | `product/v30_coding_intelligence/` | 7-step closed-loop workflow (`IssueAnalyzer` -> `RepositoryExplorer` -> `ImplementationPlanner` -> `SEARCH/REPLACE` -> `ValidationEngine` -> `RevisionController` -> Official Docker Verification) with zero held-out `test_patch` leakage. | 9/9 frozen checksums OK |
| **`v3.1`** | `product/v31_context_investigation/` | `FiveTierContextOrganizer` (Target Functions -> Class/Imports -> Deps -> Tests -> Docs/Headers + anti-dilution) & `MultiFilePlanner` (AST/graph cross-file dependency map + completeness check). | 6/6 frozen checksums OK |
| **`v3.2.0` (Final Candidate)** | `product/v32_bottleneck_corrections/` | `V32RetrievalRefiner` (gallery/tools/`.pyi` attenuation, prod `lex_norm`, URL strip + title boost, per-file-capped top-200 pool, package re-export co-occurrence), `TestFileWritePolicy`, `planning_fixes`, `SWEBenchTestEvaluator` + `run_swebench_docker_eval_v32`, and `V32CandidateOrchestrator`. | 7/7 frozen checksums OK |

---

## 2. Verified Engineering Properties of `GraphLox v3.2.0`

1. **Retrieval & Context Assembly (`V32RetrievalRefiner` + `FiveTierContextOrganizer`):**
   - Dev-5 (`budget=2600` & `4000`): **100.0% gold-file recall**, `64.5%–67.0%` gold-symbol recall, **MRR `0.667`** (vs pure BM25 `60%–70%` recall, MRR `0.433–0.467`), `358–471 ms` query latency, `14.47 MiB` peak `tracemalloc` memory.
   - Val-5: **100.0% ranked recall** (up from `50.0%` in `v3.1`), `50.0%` (`2600`) / `60.0%` (`4000`) packed recall (vs BM25 `40.0%` / `50.0%`), MRR `0.376` (vs BM25 `0.300–0.350`, `v3.1` `0.325–0.350`).
2. **Patch Safety (`TestFileWritePolicy`):**
   - Prevents unintended edits to test files (`PRODUCTION_ONLY_REJECT` / `PRODUCTION_ONLY_STRIP` / `ALLOW_TESTS`) without altering SWE-bench fixtures or false-positiving on production filenames containing `test` (`src/_pytest/unittest.py`, `contest.py`).
3. **Evaluation Fidelity (`SWEBenchTestEvaluator`):**
   - Parses exact individual pytest & Django unittest statuses, isolates pre-existing base-container failures via cached unmodified base runs, requires **100% of required `fail_to_pass` tests to PASS AND `0` new regressions**, and fails closed on collection errors or missing tests.
4. **Budget & Security Controls:**
   - Fail-closed `BudgetGuardedAnthropicCaller` with pre-call worst-case cost reservation, exact model locking (zero silent fallback), `CredentialRedactor`, and git-ignored `.env.local` credentials.
