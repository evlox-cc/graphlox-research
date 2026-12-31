# GraphLox v3.3 — Evaluator Correctness Audit

**Raw Evidence:** `experiments/research_benchmark/v33_comprehensive_audit/v33_evaluator_audit_raw.json`, `v33_live_docker_replay_raw.json`  
**Implementation:** `src/graphlox/product/v33_engineering_campaign/evaluator_v33.py` (`SWEBenchEvaluatorV33`, `parse_test_outcomes_v33`, `run_swebench_docker_eval_v33`)

---

## 1. Defects Fixed Relative to `v3.1` & `v3.2`

1. **Eliminated `v3.1` whole-suite exit-code false negatives (`astropy-8707`, `requests-1766`, `xarray-3993`).**
2. **Fixed `BUG-V33-01` (`v3.2` Django unittest summary bug):** `v3.2` parsed `FAILED (failures=1)` into a bogus failed test ID `"(failures=1)"` (verified in `v32_harness_replay_results.json`). `v3.3` rejects unittest summary footers via `_UNITTEST_SUMMARY_COUNTER_RE` and `_is_valid_test_id()`.
3. **Fixed `BUG-V33-02` (unchecked `git apply model.patch;` in Docker):** Replaced `;` with independent exit-`98` (`model.patch`) and exit-`99` (`test.patch`) sentinels so unpatched containers can never be scored.
4. **Added inline `pytest -v` parser + strict tri-state `EvalVerdict` (`RESOLVED` / `UNRESOLVED` / `INCONCLUSIVE`).**

---

## 2. Historical 5-Task Raw Log Replay (`v3.1` vs `v3.2` vs `v3.3`)

| Task ID | `v3.1` Exit-Code Verdict | `v3.2` Evaluator | **`v3.3` Evaluator Verdict** | F2P Status | Pre-Existing Fails | New Regressions |
|---|---|---|---|---|---|---|
| `astropy__astropy-8707` | `False` *(FN)* | `resolved=True` | **`RESOLVED`** | `1/1 PASSED` | 2 | **0** |
| `psf__requests-1766` | `False` *(FN)* | `resolved=True` | **`RESOLVED`** | `6/6 PASSED` | 2 | **0** |
| `pydata__xarray-3993` | `False` *(FN)* | `resolved=True` | **`RESOLVED`** | `2/2 PASSED` | 5 | **0** |
| `scikit-learn__scikit-learn-10297` *(separated)* | `True` | `resolved=True` | **`RESOLVED`** | `1/1 PASSED` | 0 | **0** |
| `django__django-13512` *(negative control)* | `False` | `resolved=False` *(fake `"(failures=1)"`!)* | **`INCONCLUSIVE` (`resolved=False`)** | `1/3 PASSED, 2 MISSING` | 0 | **0** *(no fake ID!)* |

### Open Minor Parser Observation (`BUG-V33-11`, Fail-Closed)
On `django__django-13512`, Django's `subTest` runner concatenated two test lines onto one line:
`test_json_display_for_field (admin_utils.tests.UtilsTests) ... test_label_for_field (admin_utils.tests.UtilsTests) ... ok`
`v3.3` safely refused to guess and returned **`INCONCLUSIVE` (`resolved_official_f2p=False`)** with zero fake test IDs. Supporting inline subTest-concatenated Django lines is logged for `v3.4`.

---

## 3. All 9 Adversarial Evaluator Tests (`tests/unit/product/test_v33_engineering_campaign.py`)

| # | Scenario | Expected Verdict | Actual |
|---:|---|---|---|
| 1 | All F2P pass, unrelated pre-existing fails (`FAILED (failures=2)` → `FAILED (failures=1)`) | `RESOLVED` (`0` regs) | **PASS** |
| 2 | F2P failure | `UNRESOLVED` | **PASS** |
| 3 | P2P regression (even with F2P pass) | `UNRESOLVED` | **PASS** |
| 4 | Both F2P and P2P pass | `RESOLVED` | **PASS** |
| 5 | Missing (empty) test output | `INCONCLUSIVE` | **PASS** |
| 6 | Malformed test output (0 parsed IDs) | `INCONCLUSIVE` | **PASS** |
| 7 | Test collection failure | `INCONCLUSIVE` | **PASS** |
| 8 | Execution timeout | `INCONCLUSIVE` | **PASS** |
| 9 | Docker infrastructure error | `INCONCLUSIVE` | **PASS** |
