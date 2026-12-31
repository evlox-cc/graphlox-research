# GraphLox Phase 4 — Overnight Autonomous Execution & Recovery Report

> **Date Completed:** `2026-12-23T15:07:00+0530`  
> **Experiment ID:** `phase4_imac_qwen7b_640_p0_validated`  
> **Final Status:** **`COMPLETE (640 / 640 UNIQUE CELLS)`**

---

## 1. Initial Experiment State
- Original run `research/phase4_execution/live_runs/phase4_imac_qwen7b_640/records.jsonl` contained `593` JSONL records (`590` unique `(task_id, arm, budget)` cells, `3` duplicate rows from earlier restart, `50` missing cells).
- Intact timestamped backup verified at `research/phase4_execution/backups/phase4_imac_qwen7b_640_20261223_115911` (`18 MB`). Neither original directory nor backup was modified.
- Zero active experiment processes at start; `caffeinate -dimsu` was kept running during execution and cleanly terminated after `640/640` completion.

## 2. Files Inspected & Integrity Checks
- `research/37_phase_4_preregistered_experiment_protocol.md`: `SHA-256 = 28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` (exact match, untouched).
- `research/datasets/phase_4_dataset_manifest.json`: `SHA-256 = feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` (exact match, untouched).
- `research/phase4_execution/swebench_test_patches.json`: `SHA-256 = e509efb128f930d1f0da1f8cfbdb2ae6a16db7789b96305bb75721d974c7b3f1` (`80 / 80` official `SWE-bench_Verified` `test_patch` entries).
- Git `HEAD`: `efcfc1575b89162159012dd3b7c69396669260ee` (`main`); no commits, resets, or cleans performed.

## 3. P0 Implementation Verification
- `ruff check src/graphlox/live_eval/docker_runner.py tests/unit/live_eval/test_docker_store_orchestrator_cli.py`: **PASS** (`All checks passed!`).
- `mypy src/graphlox/live_eval/docker_runner.py`: **PASS** (`Success: no issues found`).
- `pytest tests/unit/live_eval/ -q`: **PASS** (`22 / 22`, `100%`).

## 4–6. Bugs Discovered, Root Causes, Code Changes & Regression Tests
1. **Bug 1 (Pre-Existing, Remediated in P0):** `SubprocessDockerRunner.validate_patch()` (`src/graphlox/live_eval/docker_runner.py`) omitted SWE-bench `test_patch` application and conda `testbed` activation -> caused `6` false-positive `bm25_flat` passes and `6` `sympy` `rc=127` errors.
   - **Fix:** Auto-load `swebench_test_patches.json`, activate `/opt/miniconda3/bin/activate testbed`, apply `test_patch` before `task.test_command`, fail closed when `require_test_patch=True`.
   - **Regression Test:** `test_docker_runner_p0_test_patch_conda_and_fail_closed` in `tests/unit/live_eval/test_docker_store_orchestrator_cli.py`.
2. **Bug 2 (Discovered via Live Positive Control on `sympy__sympy-19783`):** Official SymPy SWE-bench images do not install `pytest` inside `/opt/miniconda3/envs/testbed/bin/`; they use `/testbed/bin/test`.
   - **Fix:** Added container-side fallback to `bin/test -C --verbose <args>` strictly when `pytest` is absent and `/testbed/bin/test` is executable (manifest untouched).
3. **Bug 3 (Operational Catch During Stage C Cell 21–22):** `django__django-16315` (`bm25_flat @ B=1000`) hit `test_timeout` (`502.5 s`), after which Docker Desktop froze and cell 22 (`aider_repomap_style`) recorded `INFRASTRUCTURE_ERROR: docker_unavailable`.
   - **Action:** Paused Stage C, restarted Docker Desktop (`DOCKER_RECOVERED after 4s`), added a pre-cell `docker.check_docker()` guard, and resumed cleanly through `640 / 640` with zero further Docker errors.
4. **Bug 4 (`store.py` Resume Semantics Observation):** `LiveEvalResultStore.completed_run_keys()` skips only `RunStatus.COMPLETED`, not `TIMED_OUT` (which would have silently retried `86` historical timeouts if `graphlox eval resume` were run directly). Stage C avoided this by filtering against all `590` existing unique `(task_id, arm, budget)` keys and executing **only** the `50` missing cells.

## 7. Positive & Negative Docker Control Results
- **Negative Controls (`4 / 4` properly FAIL):** `pydata__xarray-6938` (`rc=1`, `21.0 s`), `pylint-dev__pylint-4604` (`rc=2`, `2.1 s`), `pytest-dev__pytest-5840` (`rc=1`, `2.7 s`), `sphinx-doc__sphinx-8551` (`rc=1`, `4.0 s`) — all previously false-positive `bm25_flat` patches now return `test_failed`.
- **Positive Controls (`2 / 2` properly PASS):** Official SWE-bench gold patches on `pydata__xarray-6938` (`rc=0`, `15.3 s`) and `sympy__sympy-19783` (`rc=0`, `3.0 s`).

## 8. Stage A — Historical Applied Patches Revalidated (`39` Cells)
- All `39` previously applied patches revalidated with fixed P0 runner (logged in `research/phase4_execution/live_runs/phase4_imac_qwen7b_640_p0_validated/stage_a_revalidation_log.json`):
  - `6` old `passed` -> **`6` `test_failed`** (`0` false positives remaining).
  - `6` old `sympy` `container_startup_failed` -> **`6` `test_failed`** (all executed cleanly).
  - `26` old `test_failed` -> **`26` `test_failed`**.
  - `1` old `test_failed` (`django__django-14011 | adco_v1_2_1 | B=4000`) -> `container_startup_failed` (`rc=98`, model patch conflicted with `test_patch` in `django/test/testcases.py`).

## 9. Stage C — Remaining 50 Missing Cells Executed
- Executed exactly `50` missing cells (`590 -> 640`) in `seed=42` order with `concurrency=1` and P0 runner:
  - `0` `passed`, `0` `test_failed`, `23` `agent_patch_apply_failed`, `25` `provider_timeout`, `1` `test_timeout`, `1` `docker_unavailable`.
- Full checkpoint log preserved at `research/phase4_execution/overnight_checkpoints.md`.

## 10–11. Final Matrix Count & Outcome Distribution (`640 / 640` Unique Cells)

| Arm | Budget `B` | `n` | Resolved | `test_failed` | `patch_apply_failed` | Timeouts | Infra | Gold-File Hit | `tier2_complete_ratio` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_flat` | `1000` | `80` | `0` | `10` | `65` | `5` | `0` | `62.5%` | `0.0893` |
| `bm25_flat` | `4000` | `80` | `0` | `16` | `49` | `15` | `0` | `67.5%` | `0.2269` |
| `aider_repomap_style` | `1000` | `80` | `0` | `0` | `71` | `8` | `1` | `52.5%` | `1.0000` |
| `aider_repomap_style` | `4000` | `80` | `0` | `0` | `61` | `19` | `0` | `63.8%` | `1.0000` |
| `adco_v1_1` | `1000` | `80` | `0` | `1` | `71` | `8` | `0` | `67.5%` | `0.7485` |
| `adco_v1_1` | `4000` | `80` | `0` | `2` | `57` | `21` | `0` | `71.2%` | `0.9354` |
| `adco_v1_2_1` | `1000` | `80` | `0` | `2` | `69` | `9` | `0` | **`70.0%`** | **`1.0000`** |
| `adco_v1_2_1` | `4000` | `80` | `0` | `7` | `45` | `27` | `1` | **`81.2%`** | **`1.0000`** |
| **TOTAL** | — | **`640`** | **`0`** | **`38`** | **`488`** | **`112`** | **`2`** | — | — |

## 12–13. Timeout, Infrastructure & Resource Performance
- **Timeouts (`112 / 640`, `17.5%`):** `111` `provider_timeout` (`82` at `B=4000`, `29` at `B=1000`) + `1` `test_timeout`. Driven by CPU-only `qwen2.5-coder:7b` prefill latency (`~144–147 s` average at `B=4000`) against the frozen `180 s` cap.
- **Infrastructure Errors (`2 / 640`, `0.31%`):** `1` `rc=98` `test_patch` conflict (`django__django-14011`) + `1` transient `docker_unavailable` (`django__django-16315`).
- **System Resources:** `267.6 GiB` free disk remaining on `/` at completion; `0` throttled memory pages; `$0.00` billing (`local_ollama_zero_billing`).

## 14. Unresolved Issues
1. **7B Single-Turn Floor Effect:** `qwen2.5-coder:7b` (`Q4_K_M`, CPU-only) produced `0 / 640` resolved SWE-bench Verified tasks (`76.3%` unified-diff `git apply` failure + `17.3%` timeouts), preventing a powered test of `P1` binary resolve-rate superiority despite `adco_v1_2_1` winning gold-file retrieval (`81.2%`) and 1-hop dependency completeness (`1.0000`, `p < 1e-13`).
2. **`django__django-14011` (`rc=98`):** Model patch touched `django/test/testcases.py` overlapping `test_patch`.

## 15–16. Final Status & Recommended Next Step
- **Experiment Status:** **`COMPLETE (640 / 640 unique cells, Stage 11 & Stage 12 finished)`**.
- **Recommended Next Step (for a non-floor binary resolve-rate comparison):** Using this now-verified P0 Docker harness and all 80 pre-cached SWE-bench snapshots/images on this iMac, run a fresh `640`-cell evaluation with a frontier commercial coding model (`research/36` §5 Option C, e.g., `--provider anthropic --model claude-sonnet-4-20250514` or `--provider openai --model gpt-4.1-2025-04-14`):
  ```bash
  PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" .venv/bin/graphlox eval run \
    --manifest research/datasets/phase_4_dataset_manifest.json \
    --manifest-sha256 feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a \
    --snapshots-dir /Users/asifrec/phase4_swebench_snapshots \
    --provider anthropic --model claude-sonnet-4-20250514 \
    --arms bm25_flat,aider_repomap_style,adco_v1_1,adco_v1_2_1 --budgets 1000,4000 \
    --experiment-id phase4_imac_frontier_640 --output-dir research/phase4_execution/live_runs \
    --concurrency 1 --seed 42 --confirm-held-out --format json
  ```
