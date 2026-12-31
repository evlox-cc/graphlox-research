# GraphLox Phase 4 — P0 Implementation Report, Diagnostic Test Results & Recovery Plan

> **Date:** `2026-12-23T12:10:00+0530`  
> **Scope:** P0 Docker runner remediation (`test_patch` application + conda `testbed` activation + SymPy `bin/test` fallback), regression & live Docker control tests, offline P1 (`git apply --recount`) investigation on copies, and proposed formal-experiment recovery plan.  
> **Preserved Historical Data:** `research/phase4_execution/live_runs/phase4_imac_qwen7b_640` (`593` records) and backup `research/phase4_execution/backups/phase4_imac_qwen7b_640_20261223_115911` (`18 MB`) — **100% untouched**.  
> **Frozen Protocol & Manifest:** `research/37_phase_4_preregistered_experiment_protocol.md` and `research/datasets/phase_4_dataset_manifest.json` — **100% untouched**.  
> **Formal 640-Run Execution:** **STOPPED — awaiting user approval of the recovery plan.**

---

## 1. P0 Implementation Summary

### 1.1 Official SWE-bench `test_patch` Sidecar (Manifest Untouched)
- Fetched official `test_patch` entries for all **`80 / 80`** frozen task IDs from `princeton-nlp/SWE-bench_Verified` (`missing = []`) and stored them in an auxiliary read-only sidecar file:
  - `research/phase4_execution/swebench_test_patches.json` (`215,593` bytes).
- `research/datasets/phase_4_dataset_manifest.json` was **not modified** (`SHA-256` remains `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a`).

### 1.2 Changes to `src/graphlox/live_eval/docker_runner.py`
1. **Automatic `test_patch` resolution & fail-closed option:**
   - `SubprocessDockerRunner.__init__` accepts optional `test_patches`, `test_patches_path`, and `require_test_patch` (defaulting to auto-loading `research/phase4_execution/swebench_test_patches.json` when present).
   - `validate_patch(..., test_patch=None)` mounts `/tmp/graphlox_test_patch.diff:ro` and applies it strictly **after** the model patch (`git apply /tmp/graphlox_patch.diff || exit 99`) and **before** `task.test_command` (`git apply /tmp/graphlox_test_patch.diff || exit 98`).
   - Exit code `98` (`test_patch` apply failure) and missing required `test_patch` (when `require_test_patch=True`) are classified as `CONTAINER_STARTUP_FAILED` (infrastructure error, never agent failure and never silent pass).
2. **Conda `testbed` environment activation:**
   - Added `if [ -f /opt/miniconda3/bin/activate ]; then source /opt/miniconda3/bin/activate testbed || true; fi` at the top of the container script before `cd /testbed`.
3. **SymPy official test runner fallback (discovered during live positive control):**
   - Live container inspection of `swebench/sweb.eval.x86_64.sympy_1776_sympy-19783:latest` revealed that official SymPy SWE-bench images do **not** install `pytest` inside `/opt/miniconda3/envs/testbed/bin/` — they use SymPy's built-in `/testbed/bin/test`, whereas the frozen manifest stores `pytest -rA sympy/...`.
   - Without modifying the frozen manifest, `SubprocessDockerRunner` now checks `if command -v pytest >/dev/null 2>&1; then <task.test_command>; elif [ -x /testbed/bin/test ]; then PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning' bin/test -C --verbose <test_args>; else <task.test_command>; fi`.
4. **P1 (`git apply --recount`) NOT enabled:** Pure `git apply` remains unchanged in `docker_runner.py`.

---

## 2. Verification & Diagnostic Test Results

### 2.1 Static Checks & Unit Regression Suite (`tests/unit/live_eval/`)
Added `test_docker_runner_p0_test_patch_conda_and_fail_closed` to `tests/unit/live_eval/test_docker_store_orchestrator_cli.py`, verifying:
- Conda activation precedes model patch, which precedes `test_patch`, which precedes `task.test_command`.
- `require_test_patch=True` fails closed (`CONTAINER_STARTUP_FAILED`) if `test_patch` is missing.
- Exit code `98` (`test_patch` failure) is classified as `CONTAINER_STARTUP_FAILED`.
- Genuine test failure (`exit 1`) is classified as `TEST_FAILED` (`AGENT_TEST_FAILED`, `test_outcome=False`).

| Check | Command | Result |
|---|---|---|
| **Ruff lint** | `.venv/bin/ruff check src/graphlox/live_eval/docker_runner.py tests/unit/live_eval/test_docker_store_orchestrator_cli.py` | **PASS** (`All checks passed!`) |
| **Mypy strict** | `.venv/bin/mypy src/graphlox/live_eval/docker_runner.py` | **PASS** (`Success: no issues found`) |
| **Pytest (`live_eval`)** | `.venv/bin/pytest tests/unit/live_eval/ -q` | **PASS** (`22 / 22`, `100%`) |

### 2.2 Live Docker Negative & Positive Control Diagnostics (`SubprocessDockerRunner(require_test_patch=True)`)

| Control Type | Task ID | Patch Tested | Old Runner Verdict | Fixed P0 Runner Verdict | Exit Code | Duration |
|---|---|---|---|---|---:|---:|
| **Negative Control** | `pydata__xarray-6938` | Preserved `bm25_flat` no-op diff | `passed` *(false positive)* | **`test_failed`** (`outcome=False`) | `1` | `21.0 s` |
| **Negative Control** | `pylint-dev__pylint-4604` | Preserved `bm25_flat` wrong-file diff | `passed` *(false positive)* | **`test_failed`** (`outcome=False`) | `2` | `2.1 s` |
| **Negative Control** | `pytest-dev__pytest-5840` | Preserved `bm25_flat` example-script diff | `passed` *(false positive)* | **`test_failed`** (`outcome=False`) | `1` | `2.7 s` |
| **Negative Control** | `sphinx-doc__sphinx-8551` | Preserved `bm25_flat` wrong-file diff | `passed` *(false positive)* | **`test_failed`** (`outcome=False`) | `1` | `4.0 s` |
| **Positive Control** | `pydata__xarray-6938` | Official SWE-bench gold patch | — | **`passed`** (`outcome=True`) | `0` | `15.3 s` |
| **Positive Control** | `sympy__sympy-19783` | Official SWE-bench gold patch | `container_startup_failed` (`rc=127`) | **`passed`** (`outcome=True`) | `0` | `3.0 s` |

All **4 / 4** negative controls now properly **FAIL**, and **2 / 2** positive controls (including SymPy!) now cleanly **PASS**.

---

## 3. Offline P1 Investigation (`git apply --recount` on Copies of All 466 Failed Patches)

Executed strictly read-only (`git apply --check --recount` on temporary copies of all `466` `agent_patch_apply_failed` patches against local snapshots; zero worktrees or historical patches modified; **not enabled** in `docker_runner.py`):

| Arm | `n_failed` | Strict `git apply` | `git apply --recount` | `git apply --recount --ignore-whitespace` |
|---|---:|---:|---:|---:|
| `adco_v1_1` | `119` | `0` | `6` (`5.0%`) | `7` (`5.9%`) |
| `adco_v1_2_1` | `111` | `0` | **`10` (`9.0%`)** | `11` (`9.9%`) |
| `aider_repomap_style` | `127` | `0` | `0` (`0.0%`) | `0` (`0.0%`) |
| `bm25_flat` | `109` | `0` | `8` (`7.3%`) | `13` (`11.9%`) |
| **TOTAL** | **`466`** | **`0`** | **`24` (`5.2%`)** | **`31` (`6.7%`)** |

**Takeaway:** Although `52.8%` (`246/466`) had `corrupt patch` headers, ~90% of those *also* have mismatched context lines underneath. Enabling `--recount` recovers a modest `+24` patches (`5.2%`) — slightly favoring `adco_v1_2_1` (`+10`) over `bm25_flat` (`+8`) — without resolving `qwen2.5-coder:7b`'s underlying unified-diff context hallucination rate. Recommendation: **keep pure `git apply` (do NOT enable `--recount`)** to maintain strict protocol fidelity unless explicitly approved.

---

## 4. Proposed Formal-Experiment Recovery Plan (Awaiting Your Approval)

Because **every model response and generated patch for `590 / 640` cells is already preserved on disk** (with identical model, prompt, decoding, and cold-KV-cache policy), and **ONLY the Docker validation step (`SubprocessDockerRunner`) was defective** (affecting the `39` cells where `git apply` succeeded: `6` false-positive `passed`, `27` `test_failed`, and `6` `sympy` `container_startup_failed`), you have **two clean recovery options**:

### Option A — Re-Validate Preserved Patches with Fixed P0 Runner + Complete Final 50 Cells (Fastest, Preserves 100% of Already-Generated Inference)
1. **No historical files overwritten:** Write into a **new** experiment directory (`research/phase4_execution/live_runs/phase4_imac_qwen7b_640_p0_validated/`).
2. **Re-validate the `39` preserved cells** whose patches applied (`6` old `passed` + `27` `test_failed` + `6` `sympy` `rc=127`) using the fixed P0 `SubprocessDockerRunner(require_test_patch=True)` (`~5–10 minutes` total, zero LLM calls!), while carrying over the `466` `patch_apply_failed` and `88` `provider_timeout` records (deduplicating the `3` duplicate rows deterministically by keeping attempt 1).
3. **Run only the `50` missing cells** (`7` remaining tasks) with the fixed P0 runner (`~2 hours`), yielding a complete, valid **`640 / 640`** matrix.
4. Proceed to **Stage 11 (Statistical Analysis)** and **Stage 12 (Independent Audit & Final Report)**.

### Option B — Fresh 640-Run Execution Under a New Experiment ID (Zero Mixed-Era Provenance)
1. Keep `phase4_imac_qwen7b_640` archived as a historical pre-P0 run.
2. Launch a brand-new `640 / 640` run (`phase4_imac_qwen7b_640_v2`) from scratch with the fixed P0 `SubprocessDockerRunner(require_test_patch=True)` (`~24 hours` on this iMac, or much faster if run with a GPU / commercial API per `research/36` §5).

---

**STOPPED — Awaiting your approval** on whether to proceed with **Option A** (re-validate preserved patches + run final 50 cells), **Option B** (fresh 640-run experiment), or a different model/host before resuming formal Phase 4 execution.
