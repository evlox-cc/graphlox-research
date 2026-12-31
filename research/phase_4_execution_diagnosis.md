# GraphLox Phase 4 — Execution Pause, Preservation & Root-Cause Diagnosis

> **Date:** `2026-12-23T12:00:00+0530`  
> **Experiment ID:** `phase4_imac_qwen7b_640`  
> **Preserved Live Directory:** `research/phase4_execution/live_runs/phase4_imac_qwen7b_640`  
> **Timestamped Backup:** `research/phase4_execution/backups/phase4_imac_qwen7b_640_20261223_115911` (`18 MB`, intact copy via `cp -a`)  
> **Active Execution Processes:** `0` (`NONE_ACTIVE`; verified via `pgrep`, `ps`, and background task list)  
> **Protocol / Source Changes Made:** **None** (strictly read-only diagnosis; awaiting user approval for any fixes)

---

## 1. Preserved Matrix State & Counts

Verified directly from `research/phase4_execution/live_runs/phase4_imac_qwen7b_640/records.jsonl` against the frozen 640-cell matrix (`phase_4_dataset_manifest.json`, `SHA-256: feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a`):

| Metric | Verified Count |
|---|---:|
| **Total JSONL Records** | `593` |
| **Unique `(task_id, arm, budget)` Matrix Cells** | `590 / 640` (`92.2%`) |
| **Duplicate Cell Records** | `3` extra rows (`3` cells with 2 attempts across restart) |
| **Missing Matrix Cells** | `50` (spanning `7` tasks: `django__django-10554`, `django__django-12741`, `django__django-13121`, `django__django-13344`, `django__django-16032`, `django__django-16315`, `matplotlib__matplotlib-14623`) |
| **`COMPLETED`** | `499` (`6` `passed` [all confirmed false positives — see §2.1], `27` `agent_test_failed`, `466` `agent_patch_apply_failed`) |
| **`TIMED_OUT`** | `88` (`provider_timeout` at frozen `180 s` ceiling) |
| **`INFRASTRUCTURE_ERROR`** | `6` (`container_startup_failed`, all `sympy` tasks: `pytest: command not found`) |

### Breakdown by `(Arm, Budget)`

| Arm | Budget `B` | Records `n` | Gold-File Hit Rate | `git apply` OK (`pass + test_fail`) | Recorded `passed`* | `test_failed` | `patch_apply_failed` | `provider_timeout` | `infra_error` | Avg Input Toks | Avg Output Toks | Avg Latency (Non-TO) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_flat` | `1000` | `74` | `46/74` (`62.2%`) | `8` (`10.8%`) | `2`* | `6` | `62` | `2` (`2.7%`) | `2` | `1,587` | `242` | `77.1 s` |
| `bm25_flat` | `4000` | `74` | `50/74` (`67.6%`) | `13` (`17.6%`) | `4`* | `9` | `47` | `11` (`14.9%`) | `3` | `4,678` | `199` | `144.6 s` |
| `aider_repomap_style` | `1000` | `74` | `41/74` (`55.4%`) | `0` (`0.0%`) | `0` | `0` | `68` | `6` (`8.1%`) | `0` | `1,330` | `211` | `66.1 s` |
| `aider_repomap_style` | `4000` | `74` | `47/74` (`63.5%`) | `0` (`0.0%`) | `0` | `0` | `59` | `15` (`20.3%`) | `0` | `4,093` | `184` | `127.3 s` |
| `adco_v1_1` | `1000` | `74` | `50/74` (`67.6%`) | `1` (`1.4%`) | `0` | `1` | `66` | `7` (`9.5%`) | `0` | `1,610` | `212` | `73.1 s` |
| `adco_v1_1` | `4000` | `74` | `53/74` (`71.6%`) | `2` (`2.7%`) | `0` | `2` | `53` | `19` (`25.7%`) | `0` | `4,810` | `185` | `145.6 s` |
| `adco_v1_2_1` | `1000` | `74` | `52/74` (`70.3%`) | `2` (`2.7%`) | `0` | `2` | `67` | `5` (`6.8%`) | `0` | `1,620` | `268` | `83.0 s` |
| `adco_v1_2_1` | `4000` | `75` | **`62/75` (`82.7%`)** | `7` (`9.3%`) | `0` | `7` | `44` | `23` (`30.7%`) | `1` | `4,800` | `186` | `147.4 s` |

*\*All `6` recorded `passed` outcomes are confirmed false positives due to missing SWE-bench `test_patch` application (see §2.1).*

---

## 2. Confirmed Root Causes (Evidence-Backed)

### 2.1 CRITICAL EVALUATION-ENVIRONMENT BUG: Missing SWE-bench `test_patch` & Conda Activation (`src/graphlox/live_eval/docker_runner.py`)

- **Origin:** **Evaluation Runner (`src/graphlox/live_eval/docker_runner.py`, lines 173–179).**
- **Root Cause A (False-Positive `passed` Verdict — Invalidates All 6 `bm25_flat` Passes):**
  `SubprocessDockerRunner.validate_patch()` runs:
  ```bash
  set -e
  cd /testbed
  git apply --check /tmp/graphlox_patch.diff || exit 99
  git apply /tmp/graphlox_patch.diff || exit 99
  <task.test_command>
  ```
  It **never applies the official SWE-bench `test_patch`** (which introduces the new `FAIL_TO_PASS` regression tests; `phase_4_dataset_manifest.json` does not store `test_patch`). Because official SWE-bench images start at `base_commit`, running `<task.test_command>` without `test_patch` runs **only pre-existing `PASS_TO_PASS` tests**, which already pass at `base_commit`.
  - **Direct Evidence from the 6 Recorded `passed` Runs:**
    1. `pydata__xarray-6938` (`bm25_flat @ B=1000`): Model emitted a **no-op diff** (`-    ) -> DataArray:` / `+    ) -> DataArray:`), yet `pytest -rA xarray/tests/test_variable.py` exited `0` (`430 passed`).
    2. `pylint-dev__pylint-4604` (`bm25_flat @ B=4000`): Model edited the **wrong file** (`pylint/checkers/typecheck.py`; gold files are `variables.py` / `constants.py`), yet `tests/checkers/unittest_variables.py` exited `0` (`20 passed`).
    3. `pytest-dev__pytest-5840` (`bm25_flat @ B=4000`): Model edited an example fixture (`testing/example_scripts/collect/package_infinite_recursion/conftest.py`), yet `testing/test_conftest.py` exited `0` (`52 passed`).
    4. `sphinx-doc__sphinx-8551` (`bm25_flat @ B=1000`): Model edited the **wrong file** (`sphinx/writers/texinfo.py`; gold files are `domains/python.py` / `util/docfields.py`), yet `tests/test_domain_py.py` exited `0` (`32 passed`).
- **Root Cause B (Conda Environment Not Activated — Causes All 6 `INFRASTRUCTURE_ERROR`s):**
  `inner_script` invokes `bash -lc` without `source /opt/miniconda3/bin/activate testbed`. In all `6` `sympy` runs where the model's patch **applied cleanly** (`5` `bm25_flat`, `1` `adco_v1_2_1` on `sympy__sympy-19783`), Docker exited `127` with `bash: line 5: pytest: command not found`, misclassifying valid test runs as `container_startup_failed`.

### 2.2 Why `466 / 593` (`78.6%`) Patches Failed `git apply`

- **Origin:** **Model (`qwen2.5-coder:7b`) + Context-to-Diff Format Friction (NOT patch extraction).**
- **Patch Extraction Audit (`src/graphlox/live_eval/agent.py::extract_unified_diff`):**
  Verified across all `466` `agent_patch_apply_failed` runs: **`466 / 466` (`100.0%`)** extracted a non-empty patch containing `diff --git`, `--- a/...`, `+++ b/...`, and numeric `@@ -L,N +L,M @@` headers. Zero failures were caused by empty extraction.
- **Exact `git apply` Error Classification (`N = 466`):**
  1. **`corrupt patch at line N` — `246 / 466` (`52.8%`):** `qwen2.5-coder:7b` miscounts hunk line numbers (`-L,N +L,M`) or omits the leading space on blank context lines. Strict `git apply` (without `--recount`) rejects the entire patch if the line count is off by 1.
  2. **`patch failed / patch does not apply` — `203 / 466` (`43.6%`):** Hunk context lines or line numbers do not match the repository file (e.g., hallucinated line `123` or paraphrased code when the target body is absent or shown only as a `[T2]` signature).
  3. **`No such file or directory` — `16 / 466` (`3.4%`):** Model hallucinated a filename or wrong casing (e.g., `sklearn/decomposition/sparseCoder.py`).
  4. **`patch fragment without header` — `1 / 466` (`0.2%`):** Stray `@@` header after an unclosed hunk (`django__django-16938`).

#### Concrete Examples of Malformed / Failed Patches from Preserved Artifacts
1. **Corrupt patch (`run_d04849200e4c`, `scikit-learn__scikit-learn-25102 | adco_v1_2_1 | B=1000`):**
   - `STDERR`: `error: corrupt patch at line 23`
   - `PATCH`: Header declared `@@ -65,6 +65,7 @@` and `@@ -74,6 +75,10 @@`, but actual hunk line counts did not match the declared counts.
2. **Hunk context mismatch (`run_5cd955e02fb8`, `pydata__xarray-6938 | adco_v1_1 | B=1000`):**
   - `STDERR`: `error: patch failed: xarray/core/dataarray.py:123` / `patch does not apply`
   - `PATCH`: Model hallucinated `@@ -123,7 +123,7 @@` and fabricated `return self._swap_dims(...)` because `swap_dims` was not present at `[T3]` in the delivered context.
3. **Wrong path (`run_cfe1bbe89a8f`, `scikit-learn__scikit-learn-12682 | adco_v1_2_1 | B=1000`):**
   - `STDERR`: `error: sklearn/decomposition/sparseCoder.py: No such file or directory`

### 2.3 Why All 6 Recorded Successes Came from `bm25_flat`

- **NOT due to superior retrieval:** **`adco_v1_2_1` achieved the highest gold-file retrieval hit rate of all 4 arms** — **`82.7%` (`62/75`) at `B=4000`** and **`70.3%` (`52/74`) at `B=1000`**, outperforming `bm25_flat` (`67.6%` / `62.2%`), `adco_v1_1` (`71.6%` / `67.6%`), and `aider_repomap_style` (`63.5%` / `55.4%`).
- **True Cause (Two Interacting Factors):**
  1. **Verbatim `[T3]` Code Density:** `bm25_flat` packs 100% verbatim `[T3]` full code blocks with exact `L<start>-L<end>` headers, giving `qwen2.5-coder:7b` copyable lines (`21` applied patches total). By contrast, `aider_repomap_style` packs 100% `[T2]` signatures with zero bodies (`0 / 148` applied patches = `0.0%`), and `adco_v1_1`/`adco_v1_2_1` allocate budget to `[T1]`/`[T2]` dependency contracts (which lack line numbers/bodies), yielding fewer exact-line `[T3]` hunks for a 7B model (`3` and `9` applied patches respectively).
  2. **False-Positive Validation:** Because `docker_runner.py` omitted SWE-bench's `test_patch`, `bm25_flat`'s higher raw `git apply` rate converted directly into `6` false-positive `passed` outcomes (even on no-op and wrong-file edits).

### 2.4 Why Telemetry Reports `agent_turns = 1`, `tool_calls = 0`, and Zero Filesystem Reads

- **Origin:** **Intentional Frozen Protocol Design (NOT a bug).**
- **Evidence:** `AgentRunner.execute_task()` (`src/graphlox/live_eval/agent.py`, lines 331–374) hardcodes `agent_turns=1`, `tool_calls=0`, and `filesystem_read_files=()` to implement the frozen **Single-Turn Controlled Evaluation** mandated in `research/36_phase_4_model_provisioning_report.md` §5 (*"Zero external filesystem read tools; strictly tests context-selection quality of the supplied `B`-token context; separates model-visible context `exact_tokens` from filesystem reads `agent_filesystem_read_tokens = 0`"*). The `88` timed-out runs report `agent_turns=None` because inference timed out before `AgentTelemetry` was emitted.

### 2.5 Why `88 / 593` (`14.8%`) Hit `provider_timeout` (`180 s`)

- **Origin:** **Host Hardware (CPU-Only Inference Speed on Intel i9-9900K) × Context Size (`B = 4000`).**
- **Evidence:**
  - **`68 / 88` (`77.3%`)** of all timeouts occurred at **`B = 4000`**, where total prompt tokens average `4,678–4,810` (`adco_v1_2_1`: `30.7%` timeout rate; `adco_v1_1`: `25.7%`; `aider_repomap_style`: `20.3%`; `bm25_flat`: `14.9%`).
  - At the measured `~39–44 tok/s` CPU prefill and `~5.5–6.9 tok/s` decode on the i9-9900K, `~4,800` prompt tokens consume `~110–125 s` in prefill alone (average completed `B = 4000` latency is `144.6–147.4 s`), leaving only `~55–70 s` before the frozen `180 s` timeout — so any response `> 350–400` output tokens times out.
  - At `B = 1000`, timeouts are much lower (`2.7%–9.5%`, `20 / 88` total), occurring on long diffs or during early concurrent Docker image downloads.

---

## 3. Proposed Minimal Fixes (Awaiting User Approval — None Applied Yet)

| Priority | Target | Proposed Minimal Fix | Protocol / Validity Impact |
|---|---|---|---|
| **P0 (Mandatory)** | `src/graphlox/live_eval/docker_runner.py` | 1) Load & apply official SWE-bench Verified `test_patch` inside `/testbed` before running `task.test_command` (and verify every listed `FAIL_TO_PASS` test explicitly passes in pytest output).<br>2) Activate the container conda environment (`source /opt/miniconda3/bin/activate testbed` if present) before running `task.test_command` so `sympy` and other conda-based images do not fail with `exit 127: pytest: command not found`. | **Restores official SWE-bench `FAIL_TO_PASS` + `PASS_TO_PASS` validity** required by `research/37` §4.1 & §5.1. Eliminates false-positive passes and `sympy` `exit 127` crashes. |
| **P1 (Recommended)** | `src/graphlox/live_eval/docker_runner.py` | Use `git apply --recount --ignore-whitespace` (or `git apply --recount`) as a secondary check/apply flag — **only if approved as an explicit runner rule** — to avoid rejecting valid edits solely due to 7B hunk line-count arithmetic (`52.8%` of patch-apply failures). *(Requires explicit user decision: pure `git apply` vs `git apply --recount`.)* | Does **not** alter retrieval, model, or test validation; reduces pure unified-diff line-counting noise across all 4 arms identically. |
| **P2 (Hardware / Model Decision)** | Host / Provisioning | The `i9-9900K` CPU-only host exhibits `14.9%–30.7%` `provider_timeout` at `B = 4000` under the frozen `180 s` timeout, AND `qwen2.5-coder:7b` exhibits severe unified-diff formatting limits (`> 90%` patch-apply failure on non-BM25 arms). Consider either: (a) running the formal 640-run evaluation on a **GPU-accelerated host** (`qwen2.5-coder:7b` or `14b`, eliminating CPU timeouts) or **commercial API** (`research/36` §5 Option C), OR (b) keeping this iMac for SWE-bench Docker validation only. | Preserves the frozen `180 s` timeout and avoids invalidating `B = 4000` with CPU-speed timeouts. |

---

## 4. Risks to Experimental Validity

1. **Current 593-record dataset CANNOT be used for primary `task_success` conclusions** because `SubprocessDockerRunner` omitted SWE-bench's `test_patch`, producing `6 / 6` confirmed false-positive `passed` verdicts and `6` false `container_startup_failed` errors on `sympy`.
2. **Differential timeout attrition at `B = 4000`** (`30.7%` on `adco_v1_2_1` vs `14.9%` on `bm25_flat`) biases intent-to-treat resolve rates against arms with slightly longer prompts/outputs under CPU-only `180 s` execution.
3. **Retrieval metrics (`exp_file_hit`, `tier2_complete_ratio`, `budget_compliant`) ARE valid** from the preserved artifacts and already show `adco_v1_2_1` leading all arms (`82.7%` gold-file hit rate at `B = 4000`).

---

## 5. Recommended Verification Tests (Post-Approval, Before Any Re-Run)

1. **No-Op Patch Negative Control Test:** Run the fixed `SubprocessDockerRunner` with an empty/no-op patch on `pydata__xarray-6938`, `pylint-dev__pylint-4604`, `pytest-dev__pytest-5840`, and `sphinx-doc__sphinx-8551` -> verify **all 4 FAIL** (`FAIL_TO_PASS` tests must fail without a real fix).
2. **Gold Patch Positive Control Test:** Run the fixed `SubprocessDockerRunner` with the official SWE-bench gold patch on `pydata__xarray-6938` and `sympy__sympy-19783` -> verify **both PASS** (`exit 0`, conda `testbed` active, all `FAIL_TO_PASS` tests green).
3. **Unit Tests:** Add unit tests in `tests/unit/test_live_eval_docker.py` verifying `test_patch` application, conda activation, and explicit `FAIL_TO_PASS` verification.

---

**STOPPED.** All historical artifacts are preserved and backed up; no source files, protocol files, or records were modified. Awaiting your approval on which fixes to implement next.
