# GraphLox: Dependency-Aware Repository Intelligence, Multi-Step Context Engineering, and Bottleneck Isolation for Automated Software Engineering

**Status:** Research Preprint Draft (Grounded strictly in measured results through `v3.2.0`; Phase 5 matched live A/B and Phase 6 40-task Held-Out sections explicitly marked *Pending Execution* — zero fabricated numbers).

---

## 1. Abstract
Large Language Model (LLM) coding agents struggle on repository-scale software engineering tasks when relevant code is spread across multiple files, obscured by documentation/test noise, or constrained by fixed token budgets. We present **GraphLox**, an incremental, local-first repository intelligence and coding-workflow engine evolving from Adaptive Dependency-Aware Context Optimization (**ADCO v1.1/v1.2.1**) to **GraphLox v3.2.0** (combining hybrid BM25F + SQLite dependency-graph retrieval, 5-tier target-function-first context ordering, AST-grounded multi-file planning, strict verbatim `SEARCH/REPLACE` patch compilation, test-file write protection, and per-test regression-aware SWE-bench evaluation). Across controlled SWE-bench Verified experiments (`N = 10` Development/Validation tasks, with `40` Held-Out tasks strictly preserved untouched), we demonstrate: (i) local `qwen2.5-coder:7b` (`Q4_K_M`) achieves `0 / 30` official `fail_to_pass` resolutions even under `100%` Dev gold-file recall and `8192` context; (ii) replacing only the model with hosted `claude-sonnet-5-6` on the exact frozen `v3.1` pipeline lifts valid/applied patches to `10 / 10 (100%)` and historical official resolutions to `4 / 10 (40%)` (`60%` Dev, `20%` Val) at `\$0.0985 / task`; and (iii) forensic audit of the `6` non-resolved tasks isolates `3` harness whole-suite exit-code false-negatives, `1` test-file `test_patch` collision, and `2` retrieval ranking/packing gaps. Our frozen `v3.2.0` candidate resolves these defects offline (`245 / 245` tests, `100%` Val ranked recall, `+30 pp` Dev / `+10 pp` Val 4K retrieval recall over pure BM25) and awaits explicit authorization for final matched `BM25 vs GraphLox v3.2.0` live A/B and 40-task Held-Out evaluation.

## 2. Research Problem
How can a local-first, model-agnostic code retrieval and coding-workflow system maximize multi-file repository context quality within tight token budgets, and which bottlenecks—retrieval, context ordering, multi-file planning, patch handling, evaluation harness semantics, or base model capability—actually govern official SWE-bench task resolution?

## 3. Motivation
Prior repository-retrieval studies frequently conflate lexical file recall with downstream coding resolution, or attribute coding failures solely to retrieval without isolating model capability, patch formatting, or test-harness confounders. Our initial Django and Phase 4 experiments revealed a stark gap: higher file recall did not automatically yield passing patches on quantized local 7B models.

## 4. Related Work
GraphLox builds on sparse lexical code search (BM25/BM25F), graph-based repository mapping (Aider RepoMap, Graphify, Personalized PageRank over AST/import/call graphs), verbatim anchor-based editing (`SEARCH/REPLACE` blocks vs fragile raw unified diffs), and SWE-bench Verified container-based test evaluation.

## 5. GraphLox Architecture
GraphLox separates immutable research algorithms (`adco_v11`, `adco_v121`, `Spec 37`) from isolated versioned product engines (`src/graphlox/product/`):
- **Storage & Sync:** `DeltaRepoGraphStore` (SQLite delta updates, `18.6×` faster Django graph persistence with `100%` clean-rebuild equivalence) + `IncrementalLexicalStore` (BM25F + literal postings).
- **Retrieval (`V32RetrievalRefiner`):** Query URL/metadata cleaning + title boost, wide top-200 per-file-capped lexical pool, gallery/tools/`.pyi` attenuation, production-normalized `lex_norm`, package re-export co-occurrence discovery, and budget-adaptive hybrid graph expansion.
- **5-Tier Context Organization (`FiveTierContextOrganizer`):** Tier 1 target functions/methods -> Tier 2 enclosing class & imports -> Tier 3 implementation dependencies -> Tier 4 related tests -> Tier 5 docs/secondary.
- **Closed-Loop 7-Step Coding Workflow (`V32CandidateOrchestrator`):** `IssueAnalyzer` -> `RepositoryExplorer` -> `MultiFilePlanner` (AST/graph dependency map + production-only filtering + parsed-plan completeness guard) -> `SEARCH/REPLACE` compilation -> `TestFileWritePolicy` -> `ValidationEngine` (worktree apply + `ast.parse` + base tests ONLY) -> grounded `RevisionController` -> `SWEBenchTestEvaluator`.

## 6. ADCO Algorithm Description
ADCO (`v1.1` / `v1.2.1`) formulates budgeted code selection as submodular utility maximization over Personalized PageRank (PPR) dependency scores, requirement coverage, and multi-tier rendering (full code, signatures, summaries), accelerated `26.7×` via sparse CSR adjacency and cached AST rendering while maintaining byte-for-byte output equivalence.

## 7. Retrieval and Context Selection Methodology
Unlike naive single-pass BM25, `v3.2.0` combines: (1) lexical BM25F over symbol/file units with per-file capping (`max_nodes_per_file=2`) across a `top_k=200` pool; (2) explicit non-production attenuation (`/galleries/`, `/tools/`, `/docs/`, `/examples/`, `.pyi`) normalized against the top production hit so doc scripts cannot starve production graph seeds; (3) hybrid 1-hop graph expansion weighted by edge evidence and hub damping; (4) bounded package re-export symbol+title co-occurrence; and (5) anti-dilution 5-tier verbatim packing.

## 8. Experimental Setup
- **Splits (Zero Leakage):** 5 Development tasks (`4` multi-file), 5 unseen Validation tasks (`4` multi-file), and 40 untouched Held-Out SWE-bench Verified tasks.
- **Models Evaluated:** Local `qwen2.5-coder:7b` (`Q4_K_M`, CPU-only Intel i9-9900K / 16 GB RAM, `num_ctx=4096` and `8192`) and hosted Anthropic `claude-sonnet-5-6` (`thinking: adaptive, effort: low`, `\$2/\$10` per 1M tokens, strict `\$5.00` cap via `BudgetGuardedAnthropicCaller`). Local `gpt-oss:20b` (`12.85 GiB` weights) was halted at Phase 2 hardware audit due to a `-4.6` to `-6.1 GiB` physical RAM deficit.
- **Strict Separation of Metrics:** Retrieval recall, valid diff rate, applied patch rate, existing base-test pass rate, and official `fail_to_pass` resolution are never conflated.

## 9. Baselines
- **Pure BM25 Baseline:** Same `IncrementalLexicalStore` and `BalancedCodingContextPacker` with graph expansion, literals, hub damping, attenuation, and diversity packing disabled.
- **Historical Local Baselines:** Frozen `v2.9`, `v3.0 (4096)`, `v3.0 (8192)`, `v3.1` 5-Tier (`4096`), and `v3.1` Combined (`8192`) on `qwen2.5-coder:7b`.

## 10. Results
- **Offline Retrieval (`N = 10`, `budget = 4000`):** `v3.2.0` achieved **100.0% Dev / 60.0% Val** gold-file recall (MRR `0.667 / 0.376`) vs pure BM25 **70.0% Dev / 50.0% Val** (MRR `0.467 / 0.350`), and **100.0% Val ranked recall** (vs `50.0%` in `v3.1`).
- **Live Model Comparison on Frozen `v3.1` Combined (`N = 10`):** Swapping `qwen2.5-coder:7b` -> `claude-sonnet-5-6` lifted valid/applied patches to **`10/10 (100%)`**, existing test passes to **`5/10 (50%)`**, and historical official `fail_to_pass` resolution from **`0/10 (0%)`** to **`4/10 (40%)`** (`3/5` Dev, `1/5` Val) at **`\$0.0985 / task`** (`92.3 s` avg vs `422–595 s` local).
- **Phase 5 Matched Live A/B (`BM25 vs v3.2.0` on Claude) & Phase 6 Held-Out (`40` tasks):** *Prepared and dry-run verified; awaiting explicit user budget approval.*

## 11. Ablation Studies
Controlled Dev-5 ablations (`v3.1` campaign) isolated each variable:
- `4096 -> 8192` alone on Qwen 7B: applied `2/5 -> 3/5`, official F2P `0/5 -> 0/5`.
- 5-tier context ordering + anti-dilution at `4096`: Dev recall `70% -> 90%`, official F2P `0/5`.
- Combined (`8192` + 5-tier + multi-file): Dev recall `100%`, plan recall `90%`, first complete 2-file patch (`matplotlib-24870`), yet Qwen 7B dropped to `1/5` applied and `0/5` F2P — proving model ceiling under multi-file load.
- Offline Docker harness replay on saved Claude patches confirmed `3/3` confounded tasks (`requests-1766`, `astropy-8707`, `xarray-3993`) passed `100%` F2P with `0` regressions, `sklearn-10297` passed `29/29` under `TestFileWritePolicy(PRODUCTION_ONLY_STRIP)`, and negative control `django-13512` was strictly rejected (`resolved=False`).

## 12. Statistical Analysis
With `N = 5` per split (`N = 10` Dev+Val), we explicitly **do not claim statistical significance**. Formal paired significance testing (McNemar's exact test on official `fail_to_pass` resolution and paired bootstrap CIs on token reduction/recall) is reserved for the untouched **40-task Held-Out evaluation (Phase 6)** once authorized.

## 13. Failure Analysis
Forensic attribution across the 6 non-resolved Claude `v3.1` tasks: `3` evaluation-harness whole-suite exit-code confounders (`RC-01`), `1` test-file `test_patch` collision (`RC-02`), and `2` GraphLox retrieval misses on Validation (`RC-03`, `RC-04`) — with `0` syntax errors, `0` no-op collapses, and `0` sole model-logic failures when full gold context was delivered.

## 14. Limitations
1. Small live hosted sample (`N = 10`); matched `BM25 vs v3.2.0` live A/B and 40-task Held-Out runs are pending approval.
2. Tight `2600`-token budgets still cap packed files to `3–4`, keeping Val packed recall at `50%` despite `100%` ranked recall.
3. Package re-export edges (`__init__.py` re-exports such as `django.db.models.JSONField`) are approximated via lexical co-occurrence rather than full inter-procedural static re-export resolution.
4. No claims of production readiness or general SWE-bench superiority are made prior to Held-Out completion.

## 15. Conclusion
GraphLox demonstrates that reliable automated coding requires co-designing retrieval, context ordering, multi-file planning, patch safety, and regression-aware evaluation—and that evaluating retrieval systems through weak quantized 7B models obscures true retrieval/workflow behavior. With `GraphLox v3.2.0` frozen, tested (`245/245`), and integrity-verified (`48/48`), the project is positioned for its final controlled `BM25 vs GraphLox v3.2.0` live evaluation upon explicit budget approval.
