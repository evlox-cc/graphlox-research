# Evaluation Harness Audit (Phase 5)

**Target Cases:** `psf__requests-1766`, `astropy__astropy-8707`, `pydata__xarray-3993`.  
**Flawed Historical Evaluator:** `experiments/research_benchmark/overnight_full_campaign/model_evaluation/openrouter_campaign_runner.py:188` (`run_official_swebench_docker_eval`).  
**Machine-Readable Replay Evidence:** `experiments/research_benchmark/post_claude_bottleneck_audit/harness_replay_evidence.json`.

---

## 1. Confirmed Defect (`RC-01`)

Inspecting `openrouter_campaign_runner.py:157-191` revealed that `run_official_swebench_docker_eval()` accepts `fail_to_pass_tests: list[str]`, logs only `len(fail_to_pass_tests)`, and sets:

```python
"resolved_official_f2p": (proc.returncode == 0),
```

This violates official SWE-bench evaluation semantics: in real SWE-bench Docker containers, entire test files (e.g., `test_requests.py`, `test_header.py`, `test_dataset.py`) routinely contain pre-existing environment/network/version failures that ALREADY exit `1` on the unmodified base repository. Official SWE-bench checks whether every `FAIL_TO_PASS` test passes AND every `PASS_TO_PASS` test passes (zero regressions).

---

## 2. Empirical Offline Docker Replay (Unmodified Base vs Saved Claude Patch)

We replayed each task's official `test_command` + held-out `test_patch` inside its official SWE-bench Docker container twice: (A) on the unmodified base commit (`model_patch = None`), and (B) with Claude Sonnet 5.6's exact saved patch (`__best.patch`, zero edits):

| Task ID | Base `rc` | Patched `rc` | Required `fail_to_pass` on Base | Required `fail_to_pass` on Patched | Pre-Existing Base Failures (Still Failing on Both) | New Regressions | Strict `SWEBenchTestEvaluator` Result |
|---|---:|---:|---|---|---|---:|---|
| `psf__requests-1766` | 1 | 1 | `test_DIGESTAUTH_QUOTES_QOP_VALUE`: **FAILED** (`5` others PASSED) | **6 / 6 PASSED** | `test_conflicting_post_params`, `test_mixed_case_scheme_acceptable` | **0** | **RESOLVED** (`all_f2p=True, regs=0`) |
| `astropy__astropy-8707` | 1 | 1 | `test_card_from_bytes`: **FAILED** *(+ `test_header_fromstring_bytes` FAILED)* | **1 / 1 PASSED** *(+ `test_header_fromstring_bytes` PASSED)* | `test_fitsheader_script`, `test_fitsheader_table_feature` | **0** | **RESOLVED** (`all_f2p=True, regs=0`) |
| `pydata__xarray-3993` | 1 | 1 | `test_integrate[True]`, `test_integrate[False]`: **FAILED** *(+ 4 `test_units` integrate FAILED)* | **2 / 2 PASSED** *(+ all 4 `test_units` integrate PASSED)* | 5 `test_dataset.py` categorical/polyfit tests | **0** | **RESOLVED** (`all_f2p=True, regs=0`) |

---

## 3. Versioned Evaluator Design & Verification (`swebench_evaluator.py`)

Implemented in `src/graphlox/product/v32_bottleneck_corrections/swebench_evaluator.py` (`SWEBenchTestEvaluator`):
- Parses exact individual test outcomes for both `pytest -rA` and Django `unittest --verbosity 2`.
- Separately records `fail_to_pass_results`, `pre_existing_failures`, `new_regressions`, `environment_failure`, raw `exit_code`, and `passed_count`.
- **Strictness Guarantees (Unit-Tested in `test_rc01_evaluator_*`):**
  - Never declares `resolved_official_f2p = True` if ANY required `fail_to_pass` test fails, errors, or is missing.
  - Never declares `resolved_official_f2p = True` if ANY new regression (`failed_on_patch - failed_on_base`) occurs.
  - Fails closed when `base_output` is omitted (treating all failing tests as regressions).
  - Never rewrites historical campaign scores (`4/10` remains frozen as recorded under v1 harness).
