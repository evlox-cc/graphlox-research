# GraphLox `v3.2.0-bottleneck-rc1` — Controlled Candidate Verification

**Verification Directory:** `experiments/research_benchmark/v32_candidate_verification/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Execution Scope:** 100% offline verification (`Phases 1–6`) — **\$0.00 paid API spend, 0 model downloads, 40-task Held-Out set untouched, 41/41 protected & frozen checksums intact.**

---

## 1. Phase 1 Source Audit Checklist (Every `v3.2` Module Verified)

| Audit Requirement | Module Audited | Verification Finding | Status |
|---|---|---|---|
| Evaluation harness uses per-test F2P & P2P evidence | `v32_bottleneck_corrections/swebench_evaluator.py` | Parses exact individual `pytest -rA` and Django `unittest --verbosity 2` outcomes; checks 100% of `fail_to_pass_tests`, explicit `pass_to_pass_tests`, and base-vs-patched regressions; fails closed if `base_output=None` or collection fails. | **VERIFIED** |
| Test-file protection cannot modify benchmark fixtures | `v32_bottleneck_corrections/patch_safety_policy.py` | Pure in-memory string inspection/filtering on `model_patch` only; never writes to disk, never touches SWE-bench `test_patch` or container fixtures; zero false positives on production files containing `test` (`src/_pytest/unittest.py`, `contest.py`, `latest.py`, `backtest.py`, `attestation.py`). | **VERIFIED** |
| Retrieval filtering does not remove legitimate production files | `v32_bottleneck_corrections/retrieval_fixes.py` | Attenuates only `/galleries/`, `/gallery/`, `/tools/`, `/plot_types/`, `/extern/` and `.pyi` stubs (and disables attenuation when explicitly mentioned in the issue); verified `False` on `devtools/`, `utils/`, `cm.py`, `colors.py`. | **VERIFIED** |
| Wider candidate pools do not create uncontrolled memory growth | `v32_bottleneck_corrections/retrieval_fixes.py` | Bounded to `wide_lexical_top_k=200` and `capped_pool_size=96` (`max_nodes_per_file=2`). Measured `tracemalloc` peak across 10 repos: **14.47 MiB** (Dev, *lower* than `v3.1`'s `16.25 MiB`) and **12.95 MiB** (Val, `+0.74 MiB` vs `v3.1`'s `12.21 MiB`). | **VERIFIED** |
| Planning fallback does not invent unnecessary dependencies | `v32_bottleneck_corrections/planning_fixes.py` + `v32_orchestrator.py` | `filter_production_affected_files()` keeps test paths out of `affected_files`; `should_enforce_multifile_completeness()` returns `False` whenever `plan_parse_ok == False`, verified end-to-end in `V32CandidateOrchestrator` integration test. | **VERIFIED** |
| Zero accidental changes to frozen `v3.1` or prompts | `v32_orchestrator.py` + `frozen_v31_checksums.json` | All `6/6` frozen `v3.1` checksums unchanged (`41/41` total); `V32CandidateOrchestrator` imports and reuses frozen `_V31_IMPLEMENT_SYSTEM`, `IssueAnalyzer`, `RepositoryExplorer`, `FiveTierContextOrganizer`, `MultiFilePlanner`, `ValidationEngine`, and `RevisionController` directly. | **VERIFIED** |

---

## 2. Strictly Separated Verification Outcomes (No Conflation)

| Verification Dimension | Measured Result | Honest Boundary |
|---|---|---|
| **1. Unit & Integration Test Success** | **245 / 245 PASSED** (`6/6` `v3.2` + `2/2` `v3.1` + `237/237` prior suite) | Proves module & orchestrator correctness offline; does **not** prove live coding gain. |
| **2. Offline Retrieval Improvement (`budget=2600`)** | Dev context recall **100% -> 100%** (MRR `0.600 -> 0.717`); Val **ranked recall `50% -> 100%` (+50 pp)**, candidate recall `80% -> 90%`, MRR `0.325 -> 0.376`; Val packed context recall **`50% -> 50%`** | Ranking improved dramatically with zero Dev regression; at `2600` budget, Val packed context recall remained `50%` due to the 3–4 file packing ceiling. |
| **3. Harness & Patch-Safety Replay Correctness** | **5 / 5 expected outcomes** in live local Docker (`3/3` confounded tasks + `1/1` `sklearn-10297` stripped passed 100% F2P with `0` regressions; `1/1` negative control `django-13512` strictly rejected `resolved=False`) | Proves `SWEBenchTestEvaluator` and `TestFileWritePolicy` work accurately with zero false positives on saved patches. |
| **4. New Live Official Task Resolution** | **NOT YET MEASURED** (no new paid Claude run executed, per strict rules) | Historical Claude `v3.1` record remains `4/10`; end-to-end live `v3.2` improvement is **not claimed** until measured in a future authorized live A/B run. |
