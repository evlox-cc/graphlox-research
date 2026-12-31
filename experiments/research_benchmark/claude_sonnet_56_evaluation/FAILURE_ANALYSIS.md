# Forensic Failure Analysis (All 6 Unsuccessful Tasks Out of 10)

**Experiment:** `claude_sonnet_56_evaluation`  
**Strict Official Outcome:** `4 / 10` resolved (`django__django-16256`, `matplotlib__matplotlib-24870`, `pytest-dev__pytest-8399`, `pydata__xarray-3095`); `6 / 10` NOT resolved (`test_failure` under unmodified `run_official_swebench_docker_eval`).  
**Rule:** None of the 6 non-resolved tasks were manually repaired or reclassified as resolved.

---

## 1. Failure Classification Matrix

| Task ID | Split | Primary Failure Category | Origin Bucket | Concrete Evidence |
|---|---|---|---|---|
| `django__django-13512` | Val | **Retrieval failure -> Incomplete multi-file changes** | **B. Retrieval/Context (GraphLox)** | GraphLox retrieved `django/forms/fields.py` (`FRec=0.50`) and missed `django/contrib/admin/utils.py`. Claude cleanly fixed `forms/fields.py` (`json.dumps(value, ensure_ascii=False, cls=self.encoder)`), passing 34/35 tests; only `test_json_display_for_field` (testing `admin/utils.py`) failed. |
| `matplotlib__matplotlib-25479` | Val | **Retrieval failure + Incomplete multi-file changes** | **B. Retrieval/Context (GraphLox) + C. Model Reasoning** | GraphLox retrieved **0 / 2 gold files** (`cm.py`, `colors.py`; returned `_cm.py`, `pyplot.py`, `ticker.py`, `boilerplate.py`). Claude localized `lib/matplotlib/cm.py` from repository knowledge and edited `register()`, but did not also update `lib/matplotlib/colors.py` (`Colormap.__copy__`), leaving 4 failures in `test_colors.py`. |
| `scikit-learn__scikit-learn-10297` | Dev | **Patch application failure (official `test_patch` collision)** | **D. Patch Handling / Prompt & Harness Interaction (GraphLox)** | Claude implemented `store_cv_values=False` cleanly in `sklearn/linear_model/ridge.py` (28/28 existing tests passed), **and** added a unit test to `sklearn/linear_model/tests/test_ridge.py:589`. When Step 7 applied SWE-bench's held-out `test_patch` to line 589 of `test_ridge.py`, `git apply` failed (`patch does not apply`). |
| `psf__requests-1766` | Val | **Official test harness whole-suite exit-code confounder** | **E. Test / Environment Configuration** | Claude produced the exact 1-line gold fix in `requests/auth.py:147` (`qop="auth"`). In Docker, 90 tests passed (including Digest Auth), but 2 pre-existing offline-container tests (`test_conflicting_post_params`, `test_mixed_case_scheme_acceptable`) failed, causing `run_official_swebench_docker_eval` (`exit_code == 0` check) to mark `resolved_official_f2p = False`. |
| `astropy__astropy-8707` | Val | **Official test harness whole-suite exit-code confounder** | **E. Test / Environment Configuration** | Claude planned and patched **both** gold files (`astropy/io/fits/header.py` and `astropy/io/fits/card.py`, `PatchCov=1.00`). In Docker, `150 passed`, while 2 CLI script tests (`test_fitsheader_script`, `test_fitsheader_table_feature`) failed, causing global `exit_code = 1`. |
| `pydata__xarray-3993` | Dev | **Official test harness whole-suite exit-code confounder** | **E. Test / Environment Configuration** | Claude patched **both** gold files (`xarray/core/dataarray.py` and `xarray/core/dataset.py`, `PatchCov=1.00`). In Docker, `2,446 passed` with **0 `integrate` test failures**, while 5 unrelated categorical/polyfit tests (`test_sel_categorical*`, `test_polyfit_warnings`) failed, causing global `exit_code = 1`. |

---

## 2. Failure Attribution Breakdown (6 Unsuccessful Tasks)

| Root-Cause Origin | Count (of 6) | Task IDs |
|---|---:|---|
| **A. GraphLox Core Infrastructure / API** | 0 *(1 pre-fix pilot resolved inside adapter)* | — |
| **B. GraphLox Retrieval / Context** | **2** | `django__django-13512`, `matplotlib__matplotlib-25479` |
| **C. Model Reasoning / Coding** | **0 sole** *(1 partial secondary with B on `matplotlib-25479`)* | `matplotlib__matplotlib-25479` (secondary) |
| **D. GraphLox Prompt / Patch Handling (`test_patch` collision)** | **1** | `scikit-learn__scikit-learn-10297` |
| **E. Evaluation Harness / Docker Whole-Suite Exit-Code Check** | **3** | `psf__requests-1766`, `astropy__astropy-8707`, `pydata__xarray-3993` |

---

## 3. Critical Takeaway from Failure Analysis

Notice how clearly this refutes any simplistic single-cause narrative:
- **Zero** tasks failed due to malformed diffs, `SEARCH/REPLACE` anchor collapse, syntax regressions, or no-op edits (`10/10` applied cleanly!).
- **2 / 6** failures are **genuine GraphLox retrieval misses on unseen Validation tasks** (`admin/utils.py` and `cm.py`/`colors.py`).
- **4 / 6** failures are **GraphLox harness / prompt design defects** — specifically:
  1. Not filtering model edits to test files before applying SWE-bench's held-out `test_patch` (`scikit-learn__scikit-learn-10297`), and
  2. `run_official_swebench_docker_eval` checking global suite `exit_code == 0` instead of checking the exact `fail_to_pass` test IDs inside pytest/unittest output (`psf__requests-1766`, `astropy__astropy-8707`, `pydata__xarray-3993`).
- Also, `plan_parse_ok` was `6 / 10` (`2/5` Dev, `4/5` Val) because Claude's verbose JSON plans occasionally hit `440 + 2048` tokens when `thinking_tokens` consumed part of the budget (still falling back safely to deterministic file lists).
