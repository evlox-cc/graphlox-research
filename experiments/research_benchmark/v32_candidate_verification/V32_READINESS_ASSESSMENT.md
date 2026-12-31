# GraphLox `v3.2.0-bottleneck-rc1` — Readiness Assessment (Phase 6)

**Date:** 2026-12-29  
**Overall Readiness Status:** **READY FOR CONTROLLED LIVE A/B VALIDATION (`BM25 vs GraphLox v3.2` on Dev+Val) — NOT YET READY FOR HELD-OUT OR PRODUCTION CLAIMS**

---

## 1. Component-by-Component Readiness Verdict

| Component | Status | Verified Evidence | Remaining Gap |
|---|---|---|---|
| **Evaluation Harness (`SWEBenchTestEvaluator`)** | **VERIFIED READY** | `5/5` Docker replay cases accurate (0 false negatives on pre-existing fails, 0 false positives on `django-13512` negative control) + full edge-case unit tests. | Requires recording base-container output once per task (cacheable offline per Docker image). |
| **Patch Safety (`TestFileWritePolicy`)** | **VERIFIED READY** | `scikit-learn-10297` passed `29/29` with untouched `test_patch`; zero false positives on production filenames; integrated into `V32CandidateOrchestrator`. | None for SWE-bench evaluation mode. |
| **Planning Safety (`planning_fixes.py`)** | **VERIFIED READY** | Separates test paths from `affected_files` and disables fallback-plan completeness retries; verified end-to-end offline. | Live `plan_max_tokens=900` adaptation still needs live confirmation under `claude-sonnet-5-6`. |
| **Retrieval Refiner (`V32RetrievalRefiner`)** | **PARTIALLY IMPROVED (READY TO TEST AT 4K)** | Dev recall `100%` (MRR `+0.117`), Val ranked recall **`50% -> 100%` (+50 pp)**, bounded memory (`~13–14.5 MiB`), zero regressions. | At `token_budget=2600`, Val packed context recall stayed `50%` because rank #4–#6 files (`cm.py`, `card.py`, `colors.py`) sat right at the 3–4 file packing boundary, and package re-export edges (`admin/utils.py` #26) remain unmodeled. |
| **End-to-End Live Coding Resolution** | **UNVERIFIED (STOPPED PER RULES)** | No live paid LLM run executed during this verification phase (`$0.00` spent). | Must be measured in a controlled live `BM25 vs GraphLox v3.2` experiment using `claude-sonnet-5-6`. |

---

## 2. Explicit Next Gate Before Any Held-Out Execution

1. **Do NOT run the 40-task Held-Out dataset yet.**
2. **Next authorized experiment (when user approves ~\$2.00 spend from remaining \$3.94 Anthropic credits):**
   - Run a **matched 2-arm live A/B comparison** (`Conventional BM25` vs `GraphLox v3.2.0-bottleneck-rc1`) using `claude-sonnet-5-6`, `SWEBenchTestEvaluator` (with cached base container outputs), `TestFileWritePolicy(PRODUCTION_ONLY_REJECT)`, and `token_budget = 4000` on the same 5 Dev + 5 Val tasks.
   - Only if `GraphLox v3.2` demonstrates a clean, verified advantage over `BM25` on official `fail_to_pass` resolution (or equal resolution at significantly lower input tokens) should the frozen `v3.2` candidate advance to the 40-task Held-Out evaluation.
