# `v3.2` Regression & Integration Test Report (Phase 2 & Phase 5)

**Date:** 2026-12-29  
**Test Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`

---

## 1. Test Execution Summary

| Test Suite | Passed | Failed | Skipped | Notes |
|---|---:|---:|---:|---|
| `tests/unit/product/test_v32_bottleneck_corrections.py` | **6** | 0 | 0 | Covers RC-01 F2P/P2P/missing/collection/fail-closed/Django, RC-02 false-positive safety & all 3 policy modes, RC-03/04/05 helpers, and end-to-end `V32CandidateOrchestrator` integration |
| `tests/unit/product/test_v31_context_investigation.py` | **2** | 0 | 0 | Existing frozen `v3.1` regression tests passed untouched |
| `tests/unit/product/test_v30_coding_intelligence.py` | **2** | 0 | 0 | Existing frozen `v3.0` regression tests passed untouched |
| All remaining unit tests (`adco_v11/121/13`, `live_eval`, `product` v2.3–v2.9) | **235** | 0 | 0 | Zero regressions across entire repository |
| **TOTAL OFFLINE SUITE** | **245** | **0** | **0** | **100% PASS** |

---

## 2. Edge Cases Verified in `test_v32_bottleneck_corrections.py`

1. **Evaluation Harness (`RC-01`):**
   - Resolves when 100% F2P pass and only pre-existing base failures remain.
   - Rejects when explicit `pass_to_pass_tests` regresses even if all F2P pass.
   - Rejects when a required F2P test is `MISSING` (never executed).
   - Marks `environment_failure=True` and rejects on pytest collection / `SyntaxError`.
   - Fails closed when `base_output=None` and any test fails.
   - Parses both single-line and multi-line docstring Django `unittest --verbosity 2` output.
2. **Patch Safety (`RC-02`):**
   - Verifies zero false positives on legitimate production files containing `test` substrings (`src/_pytest/unittest.py`, `contest.py`, `latest.py`, `backtest.py`, `attestation.py`).
   - Verifies `PRODUCTION_ONLY_REJECT`, `PRODUCTION_ONLY_STRIP`, `ALLOW_TESTS`, and test-only diff rejection.
3. **Retrieval & Planning (`RC-03`, `RC-04`, `RC-05`):**
   - Verifies zero false positives on `devtools/`, `utils/`, `cm.py`, `colors.py`.
   - Verifies URL and `(last modified by ...)` metadata stripping + title emphasis.
   - Verifies `filter_production_affected_files()` and `should_enforce_multifile_completeness(plan_parse_ok=False) == False`.
4. **End-to-End Integration (`Phase 5` — `V32CandidateOrchestrator`):**
   - Synthetic git repo with `pkg/core.py`, `pkg/helper.py`, `tests/test_core.py`, and high-term-frequency `galleries/demo_compute.py`.
   - Simulated truncated plan (`plan_parse_ok=False`) + Attempt 0 modifying both `pkg/core.py` and `tests/test_core.py`.
   - Verified `PRODUCTION_ONLY_REJECT` blocked Attempt 0, triggered Revision 1, accepted production-only `pkg/core.py` patch at Attempt 1, and did NOT force a bogus edit to `pkg/helper.py`.

---

## 3. Protected Checksums & `v3.1` Invariance Verification

- **41 / 41** protected & frozen checksums verified OK (`11` protected + `3` `v2.8` + `6` `v28-CR` + `6` `v2.9` + `9` `v3.0` + `6` `v3.1`).
- **Prompt invariance:** Verified `V32CandidateOrchestrator` reuses frozen `_V31_IMPLEMENT_SYSTEM` directly with zero hidden prompt edits.
- **`v3.2` candidate checksums recorded:** `experiments/research_benchmark/v32_candidate_verification/v32_candidate_checksums.json` (`7` files).
