# Versioned Correction Plan & Isolated Implementation (`v3.2.0-bottleneck-rc1`)

**Isolated Package:** `src/graphlox/product/v32_bottleneck_corrections/`  
**Regression Test Suite:** `tests/unit/product/test_v32_bottleneck_corrections.py` (`4 / 4` PASSED; full offline suite **`243 / 243` PASSED**)  
**Frozen Layers Untouched:** ADCO v1.1/v1.2.1, Spec 37, Phase 4, v2.6, v2.7, v2.8, v28-CR, v2.9, v3.0, v3.1 (**41 / 41 checksums verified OK**).

---

## 1. Separated, Traceable Correction Modules (No Monolithic Redesign)

| Concern | Isolated Module | Root Cause(s) | Exact Behavioral Change | Verification Status |
|---|---|---|---|---|
| **1. Evaluation Harness Fix** | `v32_bottleneck_corrections/swebench_evaluator.py` | RC-01 | Replaces global `exit_code == 0` with `SWEBenchTestEvaluator`: parses exact pytest & Django unittest statuses, requires 100% `fail_to_pass` PASS AND 0 new regressions vs base container. | **Verified** (`test_rc01_evaluator_*` + real offline Docker replay on `requests-1766`, `astropy-8707`, `xarray-3993`) |
| **2. Patch Safety Fix** | `v32_bottleneck_corrections/patch_safety_policy.py` | RC-02 | Adds `TestFileWritePolicy` (`PRODUCTION_ONLY_REJECT`, `PRODUCTION_ONLY_STRIP`, `ALLOW_TESTS`) blocking unintended test-file edits before SWE-bench `test_patch` application. | **Verified** (`test_rc02_patch_safety_policy_*` + offline Docker verification on `sklearn-10297` -> `29/29` pass) |
| **3. Retrieval Fix** | `v32_bottleneck_corrections/retrieval_fixes.py` | RC-03, RC-04 | Adds `V32RetrievalRefiner` wrapping frozen `V29DebugEngine`: attenuates `/galleries/`, `/tools/`, `.pyi` stubs; normalizes `lex_norm` vs top production hit; strips URL/metadata noise & boosts title; uses per-file-capped wide top-200 lexical pool. | **Verified offline** (`DEV=100% -> 100%`, `cm.py #8->#4`, `colors.py #12->#6`, `admin/utils.py NOT_IN_RANKED->#26`) |
| **4. Planning Fix** | `v32_bottleneck_corrections/planning_fixes.py` | RC-05 | `filter_production_affected_files()` moves test files into `targeted_tests`; `should_enforce_multifile_completeness()` disables completeness retries when `plan_parse_ok == False`. | **Verified** (`test_rc03_rc04_rc05_helpers`) |
| **5. Model Integration (Next Live Stage)** | *(Adapter budget note only — no live calls in this audit)* | RC-05 | For future Claude Sonnet 5.6 runs using `v3.2`, pass `plan_max_tokens=900` (+ adaptive headroom) so verbose multi-file JSON plans achieve `100%` `plan_parse_ok`. | Documented for next authorized live A/B run |

---

## 2. Recommended Next Authorized Live Experiment (When Ready)

1. Run a **matched `BM25 vs GraphLox v3.2` A/B comparison** on the same 5 Dev + 5 Val tasks using `claude-sonnet-5-6` with:
   - `SWEBenchTestEvaluator` (RC-01, with base container reference recorded once per task),
   - `TestFileWritePolicy(PRODUCTION_ONLY_REJECT)` (RC-02),
   - `V32RetrievalRefiner` at `token_budget = 4000` (so rank #4 `cm.py`, #5 `card.py`, and #6 `colors.py` pack cleanly alongside primary files!), and
   - `planning_fixes` (RC-05).
2. Estimated cost for both arms (`10 tasks × 2 arms = 20 runs` at ~\$0.09/run): **~\$1.80–\$2.20** (fits inside the remaining **\$3.94** Anthropic credits!).
3. Keep the **40-task Held-Out dataset untouched** until GraphLox `v3.2` demonstrates a clear, verified advantage over BM25 under `claude-sonnet-5-6`.
