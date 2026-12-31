# `v3.2` Harness & Patch-Safety Docker Replay Report (Phase 4)

**Raw Replay Artifacts:** `experiments/research_benchmark/v32_candidate_verification/v32_harness_replay_results.json` and `raw_replay_outputs/<task>__base.log`, `raw_replay_outputs/<task>__patched.log`.  
**Protocol:** Replayed already-saved frozen Claude Sonnet 5.6 `.patch` files (`$0.00` API spend, zero manual edits to patches, zero modifications to SWE-bench `test_patch` fixtures) through `SWEBenchTestEvaluator` and `TestFileWritePolicy`.

---

## 1. Five-Case Docker Replay Verification Matrix

| Task ID | Split | Replay Role | `TestFileWritePolicy` Applied? | Base `rc` -> Patched `rc` | Required `fail_to_pass` Passed | Pre-Existing Base Failures Isolated | New P2P Regressions | `SWEBenchTestEvaluator` Verdict |
|---|---|---|---|---:|---|---:|---:|---|
| `psf__requests-1766` | Val | Harness confounder | No | 1 -> 1 | **6 / 6 PASSED** | 2 (`test_conflicting_post_params`, `test_mixed_case_scheme_acceptable`) | **0** | **`resolved = True`** |
| `astropy__astropy-8707` | Val | Harness confounder | No | 1 -> 1 | **1 / 1 PASSED** | 2 (`test_fitsheader_script`, `test_fitsheader_table_feature`) | **0** | **`resolved = True`** |
| `pydata__xarray-3993` | Dev | Harness confounder | No | 1 -> 1 | **2 / 2 PASSED** | 5 (`test_sel_categorical*`, `test_polyfit_warnings`) | **0** | **`resolved = True`** |
| `scikit-learn__scikit-learn-10297` | Dev | Patch-safety policy (`PRODUCTION_ONLY_STRIP`) | **Yes** (`blocked: test_ridge.py`; kept `ridge.py`) | 1 -> **0** | **1 / 1 PASSED** (`29 passed`) | 0 | **0** | **`resolved = True`** |
| `django__django-13512` | Val | **Known negative control** | No | 1 -> 1 | **2 / 3** (`test_json_display_for_field` FAILED) | 0 | 1 | **`resolved = False` (Strict Reject!)** |

---

## 2. Verification Conclusions

1. **Zero false negatives on pre-existing container failures:** All three previously confounded tasks (`requests-1766`, `astropy-8707`, `xarray-3993`) passed 100% of required `fail_to_pass` tests with **0** new regressions relative to the unmodified base container.
2. **Zero `test_patch` collisions with `TestFileWritePolicy`:** Passing `scikit-learn__scikit-learn-10297__best.patch` through `TestFileWritePolicy(PRODUCTION_ONLY_STRIP)` stripped only `test_ridge.py`, leaving Claude's exact `ridge.py` diff intact; SWE-bench's untouched `test_patch` applied cleanly and passed `29/29` tests (`exit_code = 0`).
3. **Zero false positives on genuine failures:** Replaying `django__django-13512` confirmed `SWEBenchTestEvaluator` strictly returns `resolved = False` whenever even 1 of 3 `fail_to_pass` tests fails.
4. **Historical integrity preserved:** These offline replay verifications validate the `v3.2` evaluator and patch policy; they do **not** overwrite the historical `4/10` Claude `v3.1` campaign record.
