# GraphLox v3.2.0 — Release Notes

**Version:** `3.2.0` (Frozen Final Candidate)  
**Date:** 2026-12-29  
**Isolation Guarantee:** Implemented strictly in `src/graphlox/product/v32_bottleneck_corrections/`; frozen `v3.1`, `v3.0`, `v2.9`, `v2.8`, `ADCO v1.1/v1.2.1`, and `Spec 37` remain byte-for-byte unchanged (`41 / 41` checksums verified).

---

## What's New in `v3.2.0`
1. **Per-Test Regression-Aware SWE-bench Evaluator (`swebench_evaluator.py`, RC-01):**
   - Replaces global `exit_code == 0` checks with exact per-test `pytest -rA` and Django `unittest --verbosity 2` parsing.
   - Separately tracks `fail_to_pass_results`, `pre_existing_failures` (via cached unmodified base container baseline), `new_regressions`, and `environment_failure`.
   - Verified `5 / 5` on live Docker replay (including strict rejection of negative control `django__django-13512`).
2. **Safe Test-File Write Policy (`patch_safety_policy.py`, RC-02):**
   - Adds `TestFileWritePolicy` (`PRODUCTION_ONLY_REJECT`, `PRODUCTION_ONLY_STRIP`, `ALLOW_TESTS`) preventing unintended edits to repository test files from colliding with held-out SWE-bench `test_patch` diffs.
   - Verified `29/29` pass on `scikit-learn__scikit-learn-10297` with untouched fixtures and zero false positives on production filenames (`unittest.py`, `contest.py`).
3. **Refined Production-Focused Retrieval (`retrieval_fixes.py`, RC-03 & RC-04):**
   - Attenuates `/galleries/`, `/tools/`, `/plot_types/`, `/extern/`, and `.pyi` stubs; re-normalizes `lex_norm` against the top production hit; strips URL/metadata noise with title emphasis; uses a per-file-capped wide `top_k=200` pool; and adds bounded package re-export symbol+title co-occurrence discovery.
   - Lifted Validation ranked recall from `50.0% -> 100.0%` (`+50 pp`), held Dev context recall at `100.0%` (MRR `+0.067` to `+0.117`), and outperformed pure BM25 by `+30 pp` (Dev) and `+10 pp` (Val) at 4K budget.
4. **Hardened Multi-File Planning & Orchestration (`planning_fixes.py`, `v32_orchestrator.py`, RC-05):**
   - Automatically separates test paths into `targeted_tests`, increases Step 3 `plan_max_tokens=900` without modifying frozen `MultiFilePlanner`, and disables completeness retries on unparsed fallback plans.
5. **Matched A/B Evaluation Harness (`run_matched_bm25_vs_v32.py`):**
   - Ready and dry-run verified for controlled `System A (BM25)` vs `System B (GraphLox v3.2.0)` live evaluation on `claude-sonnet-5-6` upon explicit budget approval.

## Known Limitations
- Live matched A/B (`Phase 5`) and 40-task Held-Out (`Phase 6`) evaluations have not yet been executed (awaiting explicit budget approval).
- At `2600`-token budgets, Validation packed recall remains `50%` due to the 3–4 file packing ceiling (rises to `60%` at `4000` budget).
