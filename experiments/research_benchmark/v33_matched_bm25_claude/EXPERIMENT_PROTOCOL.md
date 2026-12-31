# Experiment Protocol — GraphLox v3.3 Final Matched BM25 vs GraphLox Evaluation

**Directory:** `experiments/research_benchmark/v33_matched_bm25_claude/`  
**Runner:** `experiments/research_benchmark/v33_matched_bm25_claude/run_matched_v33_eval.py`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Objective & Research Question

**Research question:** Does frozen **GraphLox `v3.3.0-rc1`** provide more useful coding context than a pure **BM25** lexical baseline, and does that context translate into better real coding-task resolution when both systems use the exact same Claude model (`claude-sonnet-5-6`), prompts, budgets, patch safety policy, and SWE-bench Docker evaluator?

## 2. Experimental Arms (Controlled Single-Factor Difference)

- **System A (`bm25`):** Pure lexical BM25 retrieval (`enable_graph_expansion=False`, `enable_literals=False`, `enable_evidence_weighting=False`, `enable_hub_damping=False`, `enable_diversity_packing=False`, `enable_vendor_attenuation=False`, `enable_non_prod_attenuation=False`, zero AST re-export/companion provenance).
- **System B (`graphlox_v33`):** Frozen GraphLox `v3.3.0-rc1` (`V33CandidateOrchestrator.explore_v33`, manifest `V33_FROZEN_MANIFEST.json`).

**Shared identically across both arms:**
- Exact same model (`claude-sonnet-5-6`), adapter (`anthropic_budget_adapter.py`), adaptive thinking config (`thinking={"type":"adaptive"}`, `output_config={"effort":"low"}`, `+2048` headroom tokens, `temperature` omitted).
- Exact same per-task Step 1 `IssueAnalysis` (1 call per task, shared across both arms to eliminate Step 1 variance).
- Exact same `StructuredMultiFilePlannerV33`, `AdaptiveContextOrganizerV33` (`Step 2 <= 2,600` tok, `Step 3 <= 3,700` tok), frozen `_V31_IMPLEMENT_SYSTEM` prompt, `AtomicPatchSafetyPipelineV33(PRODUCTION_ONLY_REJECT)`, `ValidationEngine`, `RevisionController` (`max_revisions=2`, up to 3 attempts), and `run_swebench_docker_eval_v33`.
- Execution order alternated by task index (`idx % 2 == 0`: `bm25` then `graphlox_v33`; odd: reversed) to eliminate ordering bias.

## 3. Budget & Integrity Constraints

- **Authorized ceiling:** \$2.50 USD hard cap (fail-closed safe stop at \$2.48 USD; per-request cap \$0.25 USD).
- **Actual total spend:** **\$1.761942 USD** (72 requests, 0 errors, 0 fallbacks).
- **Held-Out protection:** 40-task Held-Out set strictly untouched.
- **Frozen artifact protection:** `41/41` original protected checksums, `9/9` `v3.3` manifest checksums, and `10/10` locked `v3.2` workspace snapshot checksums verified both pre-run and post-run.
- **Secret hygiene:** `ANTHROPIC_API_KEY` loaded from git-ignored `.env.local` in memory only; 0 secret hits across all artifacts.

## 4. Documented Minor Design Disclosure

In `run_matched_v33_eval.py`, `StructuredMultiFilePlannerV33` receives `provenances` returned by each arm's Step 2 retriever (`[]` for `bm25`, AST-proven links for `graphlox_v33`), because AST re-export/companion provenance is part of GraphLox `v3.3`'s context/dependency pipeline and not available in pure BM25. All prompts, budgets, model settings, patch policies, and evaluators remain 100% identical.
