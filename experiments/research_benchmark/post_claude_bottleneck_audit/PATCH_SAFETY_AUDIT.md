# Patch Safety Audit (Phase 4 — `scikit-learn__scikit-learn-10297`)

**Target Failure:** `scikit-learn__scikit-learn-10297` (`sklearn/linear_model/tests/test_ridge.py:589` collided with SWE-bench held-out `test_patch`).

---

## 1. Forensic Findings: Why Were Test Files Modified?

Inspecting `scikit-learn__scikit-learn-10297__claude_sonnet_56.json`, `multifile_planner.py`, `v31_orchestrator.py`, and `v29_debug/patch_pipeline.py` confirmed **four compounding causes**:

1. **`MultiFilePlanner` placed test files inside `affected_files`:** Across the 10 Claude runs, Claude included test files inside `verified_existing_files` on **6 / 10 tasks** (`sklearn-10297`, `pytest-8399`, `astropy-8707`, `django-13512`, `matplotlib-25479`, `requests-1766`), and actually emitted test-file patch hunks on **2 / 10 tasks** (`sklearn-10297` -> `test_ridge.py`; `requests-1766` -> `test_requests.py`).
2. **Implementation prompt encouraged editing every planned file:** `_V31_IMPLEMENT_SYSTEM` (`v31_orchestrator.py:42`) explicitly stated *"If the verified plan lists multiple affected files, emit an edit block for EVERY affected file"* without distinguishing production source from repository tests.
3. **Zero file-protection boundary in `compile_search_replace_to_diff_v29` / `ValidationEngine`:** Neither `v29_debug/patch_pipeline.py` nor `v30_coding_intelligence/validation_engine.py` had a policy guard preventing unrequested test-file edits during SWE-bench evaluation.
4. **Test modification was completely unnecessary for `scikit-learn__scikit-learn-10297`:**
   - **Empirical Offline Proof:** Taking Claude's exact saved patch (`scikit-learn__scikit-learn-10297__best.patch`), removing ONLY the `sklearn/linear_model/tests/test_ridge.py` hunk (leaving Claude's `sklearn/linear_model/ridge.py` edit 100% untouched), and applying official SWE-bench `test_patch` inside Docker yielded:
     - `git apply model.patch`: **OK**
     - `git apply test.patch`: **OK** (zero conflict!)
     - `pytest -rA sklearn/linear_model/tests/test_ridge.py`: **`exit_code = 0` — `29 passed, 1 xfailed`** (including `test_ridge_classifier_cv_store_cv_values`!).

---

## 2. Safe Test-File Modification Policy Implemented (`patch_safety_policy.py`)

Implemented in isolated `src/graphlox/product/v32_bottleneck_corrections/patch_safety_policy.py` without altering SWE-bench fixtures or frozen `v3.1`:

- **`is_test_file_path(rel_path)`:** Deterministically identifies test files (`tests/`, `testing/`, `test/`, `test_*.py`, `*_test.py`).
- **`TestFileWritePolicy` (3 explicit modes):**
  1. `PRODUCTION_ONLY_REJECT` *(default for SWE-bench)*: Rejects any candidate patch modifying test files and feeds a concrete error to Step 6 revision (*"Modify production source files only"*).
  2. `PRODUCTION_ONLY_STRIP`: Deterministically strips unrequested test-file hunks when valid production hunks exist (rejecting if only test files were touched).
  3. `ALLOW_TESTS`: Standard coding-agent mode when users explicitly request writing tests.
- **`filter_production_affected_files` (`planning_fixes.py`):** Automatically moves any test paths emitted by the planner out of `affected_files` into `targeted_tests`.
- **Unit Verification:** `test_rc02_patch_safety_policy_blocks_and_strips_test_file_edits` PASSED (`4/4` `v3.2` tests).
