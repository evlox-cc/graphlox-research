# GraphLox Phase 4 — Deep Forensic Failure Analysis (`qwen/qwen3-coder-next`, 40-Run Qualification)

**Date**: 2026-12-27  
**Experiment Directory**: `research/phase4_execution/live_runs/phase4_qual_qwen3_coder_next_40/`  
**Machine-Readable CSV**: `research/phase4_execution/audit/qwen3_40_run_failure_classifications.csv`  
**Model / Provider**: `openrouter` / `qwen/qwen3-coder-next` (upstream `Chutes`, `allow_fallbacks=False`)  
**Mode**: **100% OFFLINE READ-ONLY FORENSIC ANALYSIS** *(zero API calls, zero code/spec/artifact edits)*

---

## 1. Executive Summary

The 40-run qualification (`5` tasks × `4` arms × `2` budgets) completed `40 / 40` planned cells in `17m 51s` for `\$0.039183` USD with **0 timeouts** and **0 model fallbacks**, proving that the OpenRouter + `SpendingGuard` + Docker SWE-bench pipeline is operationally reliable.

However, downstream task resolution was **`0 / 40` (`0 / 5` tasks)** because **`0 / 40` patches applied cleanly via `git apply --check`**. Forensic inspection of all 40 raw responses, all 40 delivered contexts, all 5 repository snapshots, and all Docker logs identifies **two co-dominant, confirmed root causes**:

1. **Model Unified-Diff Hunk Arithmetic Failure (`31 / 40` = `77.5%`, Confirmed — Model-Related)**:
   - Only **`4 / 40`** runs actually hit `max_tokens=2048` (`finish_reason="length"`).
   - The other **`27 / 40`** invalid diffs stopped normally (`finish_reason="stop"`) yet miscounted hunk line counts in `@@ -a,b +c,d @@` (17 `invalid_hunk` + 10 non-length `truncated` count mismatches, including one literal `@@ -[line_number],7 +[line_number],7 @@` placeholder).
2. **Missing Source Line Numbers & Surrounding File Context Under Raw Unified-Diff Interface (`40 / 40` context blocks omit file line numbers; `9 / 9` structurally valid diffs failed `git apply` due to guessed line offsets and hallucinated context lines — Confirmed — Harness/Interface + Model-Related)**:
   - None of the 4 retrieval arms (`bm25_flat`, `aider_repomap_style`, `adco_v1_1`, `adco_v1_2_1`) include file line numbers in delivered context blocks, and multi-tier symbol rendering strips surrounding lines/headers.
   - Forced to emit exact `git apply`-compatible unified diffs in a single turn without line numbers, all **`9 / 9`** structurally valid diffs guessed fake line offsets (`:1`, `:100`, `:1234`) and hallucinated surrounding import/context lines (`6.7%`–`61.5%` exact line match against the actual snapshot files), causing `git apply --check` to reject every single one.
3. **Retrieval Coverage Gaps on Specific Tasks (`RC-04` — Retrieval-Related)**:
   - On `pydata__xarray-3305` (`expected_files: dataset.py, variable.py`), **0 / 4 arms** retrieved either gold file at 1K or 4K (`0.0%` gold file recall); the model therefore targeted `xarray/core/dataarray.py` across all 8 runs.
   - Across all 5 tasks at 4,000 tokens, `adco_v1_2_1` and `adco_v1_1` tied for the highest gold-file recall (**`46.7%`** vs `36.7%` for `bm25_flat` and `aider_repomap_style`) and maintained `1.000` `tier2_complete_ratio` (vs `0.047` for `bm25_flat`), but **0% patch application masked all downstream retrieval differences**.

---

## 2. Phase 1 — Experiment Integrity Verification

Inspected `records.jsonl`, `summary.json`, `summary.csv`, `provider_routing_telemetry.jsonl`, all 41 attempt directories under `artifacts/`, and all 11 protected checksums:

| Integrity Check | Verified Result |
|---|---|
| `records.jsonl` rows | `41` total attempts (`40` unique planned `(task_id, arm, budget)` cells + `1` retryable `INFRASTRUCTURE_ERROR` on `pydata__xarray-3305` `adco_v1_2_1@1000` `att001`, cleanly retried and completed on `att002`) |
| `summary.json` vs `records.jsonl` | **Exact match**: `total_attempts=41`, `COMPLETED=40`, `INFRASTRUCTURE_ERROR=1`, `passed_count=0` |
| `summary.csv` rows | `41` data rows (1:1 with `records.jsonl`) |
| `provider_routing_telemetry.jsonl` | `40` successful calls; `40/40` returned `qwen/qwen3-coder-next` via `Chutes` (**zero fallback**) |
| Token & cost reconciliation | `records.jsonl` == `provider_routing_telemetry.jsonl` to `0.00e+00`: **`129,400`** input tokens, **`32,304`** output tokens, **`\$0.03918277`** USD |
| Summary vs raw inconsistencies | **None found.** |
| Protected checksums | **`11 / 11` EXACT MATCH** (unchanged before and after analysis) |

---

## 3. Phase 2 — All 40 Response Classifications

Every one of the 40 final cells is classified in [qwen3_40_run_failure_classifications.csv](file:///Users/asifrec/Desktop/graphlox/research/phase4_execution/audit/qwen3_40_run_failure_classifications.csv):

| Class | Description | Count (of 40) | Share |
|---|---|---:|---:|
| **A** | Plausible/gold-targeted patch with malformed diff formatting (hunk count arithmetic error) | **18** | `45.0%` |
| **F** | Hallucinated code/context lines (either malformed diff or valid diff failing `git apply`) | **12** | `30.0%` |
| **D** | Patch targets incorrect (non-gold) file (`xarray/core/dataarray.py`) | **5** | `12.5%` |
| **B** | Truncated patch hitting `max_tokens=2048` (`finish_reason="length"`) | **4** | `10.0%` |
| **H** | Correct-looking gold-file implementation that passed diff validation but could not apply | **1** | `2.5%` |

*(No runs fell into C, E, G, or I independently of A/B/D/F/H; 0 runs were empty.)*

---

## 4. Phase 3 — Analysis of the 31 Invalid Diffs

All 31 invalid diffs were rejected by `validate_unified_diff()` BEFORE Docker (zero silent repair):

1. **True `max_tokens=2048` Output Truncation (`4 / 31` = `12.9%` of invalid diffs)**:
   - `sphinx-doc__sphinx-8551` (`bm25_flat@4000`, `run_f8446311be08_att001`): `2048` output tokens, `finish_reason="length"`, `pv=truncated`.
   - `pydata__xarray-3305` (`bm25_flat@4000`, `run_d5bdd62a5f52_att001`): `2048` output tokens, `finish_reason="length"`, `pv=invalid_hunk`.
   - `pydata__xarray-3305` (`adco_v1_2_1@1000`, `run_e9764bbb7fd1_att002`): `2048` output tokens, `finish_reason="length"`, `pv=truncated`.
   - `pydata__xarray-3305` (`adco_v1_2_1@4000`, `run_97a83d9aa470_att001`): `2048` output tokens, `finish_reason="length"`, `pv=invalid_hunk`.
2. **Non-Truncated Hunk Line-Count Arithmetic Errors (`27 / 31` = `87.1%` of invalid diffs, all `finish_reason="stop"`)**:
   - **Underestimated header counts (`invalid_hunk`, `15` runs)**: e.g., `sphinx-doc__sphinx-8551` `adco_v1_1@4000` (`header -10/+15, body -11/+16`), `sympy__sympy-19783` `bm25_flat@1000` (`header -6/+7, body -6/+8`).
   - **Overestimated header counts (`truncated` label in validator despite `finish_reason="stop"`, `11` runs)**: e.g., `pylint-dev__pylint-8898` `bm25_flat@4000` (`expected -11/+18, got -8/+14`), `sympy__sympy-19783` `adco_v1_2_1@1000` (`expected -6/+11, got -5/+11`).
   - **Literal placeholder hunk header (`1` run)**: `sphinx-doc__sphinx-8551` `adco_v1_1@1000` (`run_85b36afd421a_att001`) emitted `@@ -[line_number],7 +[line_number],7 @@ class PythonDomain(...)` — direct proof that the model lacked file line numbers!
3. **Formatting vs Implementation**: In `18 / 31` invalid runs (Class A), the model targeted the right gold file and proposed a plausible code edit, but failed purely on raw unified-diff arithmetic (and would still face line-offset/context mismatches in `git apply`).

---

## 5. Phase 4 — Analysis of All 9 Structurally Valid Diffs

All 9 structurally valid diffs reached Docker and failed `git apply --check` (exit code `99`):

| # | Task ID | Arm @ Budget | Attempt ID | Target File | Gold File? | Hunk Line Guesses | Exact Ctx/Rm Line Match | Class | Exact `git apply` Failure Cause |
|---:|---|---|---|---|---|---|---:|---|---|
| 1 | `sphinx-doc__sphinx-8551` | `aider@4000` | `run_f1f3b5c75a0c_att001` | `sphinx/domains/python.py` | Yes | `:1234` | `22.2%` | **F** | File not in context; hallucinated context lines & fake line `1234` |
| 2 | `sphinx-doc__sphinx-8551` | `adco_v1_2_1@4000` | `run_b10f31aa45a1_att001` | `sphinx/domains/python.py` | Yes | `:1` | `6.7%` | **F** | Guessed line `1` and hallucinated surrounding file lines |
| 3 | `sympy__sympy-19783` | `aider@1000` | `run_c9eb6df75ac4_att001` | `sympy/physics/quantum/dagger.py` | Yes | `:1`, `:100` (file is 89 lines!) | `41.7%` | **F** | Hallucinated imports & hunk at line `100` in an 89-line file |
| 4 | `sympy__sympy-19783` | `aider@4000` | `run_e6fb92ebc6d1_att001` | `sympy/physics/quantum/operator.py` | Yes | `:1`, `:180` | `61.5%` | **H** | Plausible `IdentityOperator.__mul__` logic, but hallucinated top-of-file imports (`:1`) |
| 5 | `sympy__sympy-19783` | `adco_v1_1@1000` | `run_b855aa6f8251_att001` | `sympy/physics/quantum/operator.py` | Yes | `:1`, `:100`, `:110` | `36.4%` | **F** | Hallucinated non-existent import `from sympy.physics.quantum.identity import IdentityOperator` |
| 6 | `pydata__xarray-3305` | `bm25@1000` | `run_0128fa035d30_att001` | `xarray/core/dataarray.py` | **No** | `:1` | `23.1%` | **D** | Gold files (`dataset.py`, `variable.py`) not retrieved; targeted `dataarray.py` with fake lines |
| 7 | `pydata__xarray-3305` | `aider@1000` | `run_e42510a00763_att001` | `xarray/core/dataarray.py` | **No** | `:1844` | `50.0%` | **D** | `aider@1000` delivered `27` tokens / `0` files; model guessed from parametric memory |
| 8 | `pydata__xarray-3305` | `aider@4000` | `run_e2bbbb847a86_att001` | `xarray/core/dataarray.py` | **No** | `:3280` | `57.1%` | **D** | Gold files not retrieved; targeted `dataarray.py` with mismatched context lines |
| 9 | `pylint-dev__pylint-8898` | `aider@1000` | `run_a9b8b99f4d80_att001` | `pylint/config/argument.py` | Yes | `:1` | `46.2%` | **F** | Guessed line `1` and hallucinated surrounding lines in `argument.py` |

**Key Finding**: Even on the single best valid diff (`run_e6fb92ebc6d1_att001`, Class H, `sympy__sympy-19783` `aider@4000`), the model invented a top-of-file import hunk at `@@ -1,6 +1,7 @@` containing non-verbatim imports (`from .operator import Operator` inside `operator.py` itself!), guaranteeing `git apply` rejection.

---

## 6. Phase 5 & 6 — Retrieval Quality & Per-Arm / Per-Budget Comparison

| Arm | Budget | Mean Gold File Recall | Mean Symbol-in-Ctx Recall | Mean `tier2_complete_ratio` | Valid Diffs | True 2048 Trunc | Hunk Arith Errors | Gold File Targeted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_flat` | 1,000 | `26.7%` | `45.8%` | `0.200` | `1 / 5` | `0 / 5` | `4 / 5` | `4 / 5` |
| `bm25_flat` | 4,000 | `36.7%` | `50.0%` | `0.047` | `0 / 5` | `2 / 5` | `3 / 5` | `4 / 5` |
| `aider_repomap_style` | 1,000 | `36.7%` | `52.5%` | `1.000` | `3 / 5` | `0 / 5` | `2 / 5` | `4 / 5` |
| `aider_repomap_style` | 4,000 | `36.7%` | `52.5%` | `1.000` | `3 / 5` | `0 / 5` | `2 / 5` | `4 / 5` |
| `adco_v1_1` | 1,000 | `36.7%` | `34.2%` | `1.000` | `1 / 5` | `0 / 5` | `4 / 5` | `4 / 5` |
| `adco_v1_1` | 4,000 | **`46.7%`** | `45.8%` | `1.000` | `0 / 5` | `0 / 5` | `5 / 5` | `4 / 5` |
| `adco_v1_2_1` | 1,000 | `36.7%` | `35.0%` | `1.000` | `0 / 5` | `1 / 5` | `4 / 5` | `4 / 5` |
| `adco_v1_2_1` | 4,000 | **`46.7%`** | `41.7%` | `1.000` | `1 / 5` | `1 / 5` | `3 / 5` | `4 / 5` |

- **ADCO v1.2.1 vs Baselines (No Statistical Significance Claimed on `n=5`)**:
  - At `4,000` tokens, `adco_v1_2_1` achieved higher gold-file recall (`46.7%` vs `36.7%` for `bm25_flat` and `aider_repomap_style`) and `1.000` `tier2_complete_ratio` (vs `0.047` for `bm25_flat`), notably retrieving `sphinx/domains/python.py` where both `bm25_flat` and `aider_repomap_style` scored `0.0%`.
  - Conversely, `aider_repomap_style` produced `6 / 9` of the structurally valid diffs (likely because shorter/simpler contexts led the model to emit smaller diffs with fewer hunk-counting mistakes), yet still achieved **`0 / 10` applied patches**.

---

## 7. Phase 7 — Root Cause Register

| ID | Description | Evidence (Exact Run IDs) | Affected Runs | Affected Arms | Category | Confidence | Status |
|---|---|---|---:|---|---|---|---|
| **RC-01** | Delivered context omits source line numbers and contiguous surrounding file context required by raw `git apply` unified diffs | `run_85b36afd421a_att001` (`@@ -[line_number],7`), `run_b10f31aa45a1_att001` (`:1`), `run_e6fb92ebc6d1_att001` (`:1`) | **40 / 40** *(all contexts)* | All 4 arms | Harness / Interface | **High** | **Confirmed** |
| **RC-02** | Model miscounts unified-diff hunk line counts (`@@ -a,b +c,d @@`) despite normal completion (`finish_reason="stop"`) | `run_bb3d92dd67f8_att001`, `run_61e664983bf5_att001`, `run_64831fd6a392_att001`, `run_967ec0c8fe4d_att001` (+23 more) | **27 / 40** | All 4 arms | Model | **High** | **Confirmed** |
| **RC-06** | Model hallucinates surrounding context lines, top-of-file imports, and line offsets when emitting unified diffs | `run_b855aa6f8251_att001` (fake `quantum.identity`), `run_c9eb6df75ac4_att001` (line `100` in 89-line file), `run_f1f3b5c75a0c_att001` (`:1234`) | **16 / 40** *(incl. 9/9 valid diffs)* | All 4 arms | Model + Interface | **High** | **Confirmed** |
| **RC-04** | Incomplete gold-file retrieval (`0/2` on `pydata__xarray-3305` for all arms; `0/2` on `sphinx-8551` for `bm25`/`aider` and 1K ADCO) | `run_e42510a00763_att001` (`27` toks / `0` files), `run_0128fa035d30_att001`, `run_61e664983bf5_att001` | **33 / 40** | All 4 arms | Retrieval | **High** | **Confirmed** |
| **RC-05** | Model targeted non-gold file (`xarray/core/dataarray.py`) when gold files (`dataset.py`, `variable.py`) were absent | `run_0128fa035d30_att001`, `run_e42510a00763_att001`, `run_e2bbbb847a86_att001` (+5 more on `xarray-3305`) | **8 / 40** | All 4 arms | Retrieval → Model | **High** | **Confirmed** |
| **RC-03** | Output hit frozen `max_tokens=2048` ceiling (`finish_reason="length"`), cutting off diff mid-hunk | `run_f8446311be08_att001`, `run_d5bdd62a5f52_att001`, `run_e9764bbb7fd1_att002`, `run_97a83d9aa470_att001` | **4 / 40** | `bm25_flat`, `adco_v1_2_1` | Model + Budget | **High** | **Confirmed** |
| **RC-07** | Transient upstream `provider_unavailable` error (recovered cleanly on 1st retry) | `run_e9764bbb7fd1_att001` | **1 / 41** attempts | `adco_v1_2_1` | Infrastructure | **High** | **Confirmed (non-blocking)** |

**Unresolved Questions**:
1. What fraction of `qwen/qwen3-coder-next`'s proposed code fixes would pass SWE-bench tests if delivered through a search-and-replace / line-numbered edit interface instead of raw `git apply` unified diffs? *(Cannot be established without a separate protocol-amended experiment.)*
2. Can a top-tier frontier model (e.g., `anthropic/claude-sonnet-4` or `openai/gpt-4.1`) reliably apply raw unified diffs under the exact frozen Spec 37 prompt when line numbers are absent from retrieved context? *(Needs a 5-task qualification test.)*

---

## 8. Phase 8 — Recommendations (Not Implemented)

### A. Free Offline Investigations
1. Audit `pydata__xarray-3305` retrieval logs to determine why all 4 arms missed `xarray/core/dataset.py` and `xarray/core/variable.py` (likely because the issue mentions `DataArray.quantile`, whose implementation delegates to `Dataset.quantile` -> `Variable.quantile`).
2. Audit `validate_unified_diff()`'s error labels so non-truncated hunk-count overestimates (`finish_reason="stop"`) are distinguished from true `max_tokens` output truncations in future diagnostic reports.

### B. Engineering Improvements Preserving Frozen Research
1. Keep Spec 37 (`phase4.4a`) completely frozen, and evaluate whether a **versioned Spec 37b / v2 harness adapter** (opt-in, non-default) should:
   - Include exact source file line numbers (`L123: ...`) in rendered context blocks across ALL 4 arms identically, and/or
   - Support a structured search-and-replace patch adapter (`SEARCH`/`REPLACE` blocks applied deterministically to generate a valid `git diff`) so downstream evaluation measures **code-fixing ability + retrieval quality** rather than **unified-diff line-counting arithmetic**.

### C. Issues Requiring Another Model Run
1. **Before amending Spec 37**: Qualify a stronger frontier model (`anthropic/claude-sonnet-4` or `openai/gpt-4.1` via OpenRouter) on these exact same 5 tasks (40 runs, `\$5` cap) to establish whether the frozen raw unified-diff interface has a non-zero apply/resolution rate with frontier models, or whether `RC-01` (missing line numbers in context) blocks even frontier models.
2. **Do NOT run Stage 1 (80 runs) or the 640-run experiment with `qwen/qwen3-coder-next`** under the current raw unified-diff interface.
