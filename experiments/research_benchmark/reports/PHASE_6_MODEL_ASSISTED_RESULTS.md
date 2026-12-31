# GraphLox Research Benchmark — Phase 6 Model-Assisted Evaluation Results

**Date**: 2026-12-27  
**Experiment**: `research_benchmark_django_10_v1` (Phase 6 — Option 1: Unmodified GraphLox v2.6 vs Independent BM25)  
**Model**: `qwen2.5-coder:7b` (`Q4_K_M`, `digest: dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`) via local Ollama `0.40.26`  
**Scope**: `10` frozen Django SWE-bench tasks × `2` conditions = **`20` model evaluations** (`2,000`-token retrieval budget, `1,866.52s` total)  
**Protected Checksums**: **`11 / 11` EXACT MATCH** (verified before and after Phase 6 execution).

---

## 1. Experiment Methodology

- **Design**: Paired within-task comparison of **Condition A (`A_bm25_baseline`)** vs **Condition B (`B_graphlox_v26`, unmodified `v2.6.0-repo-intel`)** on the exact 10 Django tasks frozen in Phase 1 (`tasks/tasks_public.json`), reusing the exact preserved Phase 1 retrieval contexts at the `2,000`-token budget.
- **Anti-Leakage & Fairness**:
  - Identical task description, system prompt, user prompt template, model digest, generation options, and base commit per task.
  - Deterministic seeded A/B execution order (`seed=42`, `randomized_condition_order(task_id)`).
  - Gold patches, expected files, expected symbols, and test details were never passed to retrievers or the model.
  - Patches were extracted, structurally validated (diff headers + hunk arithmetic), applied in isolated detached git worktrees (`git apply --check`, `git apply`, `git status --porcelain`), and tested inside official SWE-bench Docker containers (`swebench/sweb.eval.x86_64.django_1776_django-<num>:latest`).
- **Important Methodological Disclosure (Test Patch Scope)**:
  - The local `research/phase4_execution/swebench_test_patches.json` file did not contain the held-out `test_patch` diffs for these 10 Django tasks. Consequently, Docker test execution ran the repository's **existing test suite** for each task's target module (`pass_to_pass` regression suite) rather than newly injected `fail_to_pass` tests. Therefore, runs marked `resolved` in the raw CSV represent **"Patch Applied + Existing Target Test Suite Passed (`pass_to_pass`)"** and are reported with this explicit caveat rather than claimed as full SWE-bench `fail_to_pass` resolutions.

---

## 2. Model Configuration & Verified Warmup

- **Endpoint**: `http://127.0.0.1:11434/api/generate` (verified via `/api/ps`)
- **Model**: `qwen2.5-coder:7b` (`7.6B`, `Q4_K_M`, `context_length = 32,768`, CPU inference on Intel Core i9-9900K `x86_64`)
- **Pinned Options**: `temperature = 0.0`, `top_p = 1.0`, `seed = 42`, `num_ctx = 8192`, `num_predict = 2048`, `keep_alive = "20m"`, `timeout = 300s`.
- **Warmup Verification (recorded separately from generation latency)**:
  - 1-task validation warmup: `warmup_elapsed_s = 12.58s`, `load_duration_ms = 11,933.29ms`, verified loaded in `/api/ps` with exact digest `dae161e27b0e...`.
  - 20-run evaluation warmup: `warmup_elapsed_s = 0.26s`, `load_duration_ms = 0.57ms`, verified loaded in `/api/ps` (`size = 5,470,494,392` bytes, `size_vram = 0`).

---

## 3. Patch Pipeline Investigation & 1-Task Validation (`django__django-10554`)

1. **Patch Pipeline Investigation**: Inspection of the Phase 1 validation record (`model_runs/pipeline_validation_1task.json`) confirmed that `git apply --check` returned exit code `1` (`error: patch failed: django/db/models/query.py:170: patch does not apply`), so `patch_application_failure` was accurate. The pipeline was further hardened into four explicit stages (`extract_unified_diff`, `validate_unified_diff`, `apply_patch_in_isolated_worktree` checking both `--check` and actual `git apply` + `git status --porcelain`, and `run_swebench_docker_tests`), verified by `2 / 2` deterministic unit tests in `scripts/test_patch_pipeline.py`.
2. **1-Task Validation (`django__django-10554`, order `B -> A`)**:
   - `B_graphlox_v26`: `87.79s`, `prompt_tok = 3,234`, `out_tok = 113`, valid diff → `patch_application_failure` (`0` timeouts).
   - `A_bm25_baseline`: `73.84s`, `prompt_tok = 3,177`, `out_tok = 131`, valid diff → `patch_application_failure` (`0` timeouts).

---

## 4. All 20 Run Results (`metrics/phase6_20runs.csv`)

| Task ID | Cond | Order | Ctx Tok | Prompt Tok | Out Tok | File Rec | Sym Rec | Ret ms | Wall (s) | Valid | Applied | Tests | Final Classification |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|:---:|---|
| `django__django-10554` | B (`v2.6`) | 1 | 1,959 | — | — | 0.00 | 0.00 | 950.6 | 300.0 | No | No | No | `environment_failure` (timeout) |
| `django__django-10554` | A (`BM25`) | 2 | 1,971 | 3,177 | 131 | 0.00 | 0.00 | 233.4 | 22.9 | Yes | No | No | `patch_application_failure` |
| `django__django-11138` | A (`BM25`) | 1 | 1,846 | 3,171 | 196 | 0.00 | 0.00 | 283.8 | 98.0 | Yes | No | No | `patch_application_failure` |
| `django__django-11138` | B (`v2.6`) | 2 | 1,824 | 3,235 | 249 | 0.00 | 0.00 | 1,362.3 | 89.7 | Yes | No | No | `patch_application_failure` |
| `django__django-11333` | A (`BM25`) | 1 | 1,922 | 2,582 | 156 | 0.50 | 0.00 | 214.8 | 76.7 | Yes | **Yes** | **Pass (2/2)** | **`resolved`* (`pass_to_pass`)** |
| `django__django-11333` | B (`v2.6`) | 2 | 1,942 | 2,746 | 168 | 0.50 | 0.33 | 924.2 | 78.2 | No | No | No | `validation_failure` |
| `django__django-11400` | B (`v2.6`) | 1 | 1,951 | 2,629 | 251 | 0.33 | 0.20 | 966.5 | 93.6 | Yes | No | No | `patch_application_failure` |
| `django__django-11400` | A (`BM25`) | 2 | 1,969 | 2,541 | 168 | 0.33 | 0.60 | 152.5 | 73.7 | Yes | **Yes** | Fail (1/58) | `test_failure` |
| `django__django-11532` | A (`BM25`) | 1 | 1,852 | 2,807 | 294 | 0.20 | 0.00 | 233.8 | 103.8 | No | No | No | `validation_failure` |
| `django__django-11532` | B (`v2.6`) | 2 | 1,947 | 3,120 | 146 | 0.20 | 0.00 | 1,303.2 | 74.3 | No | No | No | `validation_failure` |
| `django__django-11734` | B (`v2.6`) | 1 | 1,936 | 2,664 | 132 | 0.00 | 0.00 | 815.6 | 76.0 | Yes | No | No | `patch_application_failure` |
| `django__django-11734` | A (`BM25`) | 2 | 1,971 | 2,628 | 154 | 0.00 | 0.00 | 158.5 | 76.2 | Yes | No | No | `patch_application_failure` |
| `django__django-11885` | A (`BM25`) | 1 | 1,925 | 2,488 | 271 | 0.50 | 0.50 | 171.5 | 92.7 | Yes | No | No | `patch_application_failure` |
| `django__django-11885` | B (`v2.6`) | 2 | 1,934 | 2,721 | 211 | 0.50 | 0.00 | 798.0 | 83.0 | No | No | No | `validation_failure` |
| `django__django-12155` | A (`BM25`) | 1 | 1,760 | 2,198 | 190 | 0.50 | 0.25 | 165.1 | 73.2 | Yes | **Yes** | **Pass (7/7)** | **`resolved`* (`pass_to_pass`)** |
| `django__django-12155` | B (`v2.6`) | 2 | 1,977 | 2,737 | 165 | 0.00 | 0.00 | 847.7 | 81.4 | Yes | No | No | `patch_application_failure` |
| `django__django-12325` | B (`v2.6`) | 1 | 1,934 | 2,611 | 137 | 0.50 | 0.00 | 809.0 | 74.5 | No | No | No | `validation_failure` |
| `django__django-12325` | A (`BM25`) | 2 | 1,969 | 2,620 | 397 | 1.00 | 0.00 | 170.8 | 112.7 | Yes | No | No | `patch_application_failure` |
| `django__django-12406` | B (`v2.6`) | 1 | 1,924 | 2,648 | 118 | 0.00 | 0.00 | 821.6 | 74.4 | Yes | No | No | `patch_application_failure` |
| `django__django-12406` | A (`BM25`) | 2 | 1,642 | 2,263 | 129 | 0.00 | 0.00 | 186.0 | 59.8 | Yes | **Yes** | **Pass (166/166)** | **`resolved`* (`pass_to_pass`)** |

---

## 5. Aggregate Comparison (`metrics/phase6_summary.json`)

| Metric (10 Django Tasks, 2,000-Token Budget) | Condition A (`A_bm25_baseline`) | Condition B (`B_graphlox_v26`) |
|---|---:|---:|
| **Patch Extracted** | **`10 / 10` (`100%`)** | `9 / 10` (`90%`, 1 timeout) |
| **Structurally Valid Unified Diff** | **`9 / 10` (`90%`)** | `5 / 10` (`50%`) |
| **Patch Applied in Isolated Worktree** | **`4 / 10` (`40%`)** | `0 / 10` (`0%`) |
| **Existing Docker Test Suite Passed (`pass_to_pass`*)** | **`3 / 10` (`30%`)** | `0 / 10` (`0%`) |
| **Test Failures (Applied but Failed Tests)** | `1 / 10` (`django__django-11400`) | `0 / 10` |
| **Environment Failures (Timeouts)** | **`0 / 10`** | `1 / 10` (`django__django-10554`) |
| **Mean Retrieval File Precision / Recall / F1** | **`26.67%` / `30.33%` / `0.2750`** | `16.17%` / `20.33%` / `0.1701` |
| **Mean Retrieval Symbol Recall** | **`13.50%`** | `5.33%` |
| **Mean Retrieved Context Tokens** | **`1,882.7`** | `1,932.8` |
| **Mean Actual Ollama Prompt Tokens** | **`2,647.5`** | `2,790.1` |
| **Mean Output Tokens** | `208.6` | `175.2` |
| **Mean Retrieval Query Latency** | **`197.0 ms`** | `959.9 ms` |
| **Mean Model Generation Duration** | `33,292.7 ms` | **`28,123.0 ms`** |
| **Mean Total Model Duration (valid runs)** | **`78,954.0 ms`** (`79.0s`) | `80,556.0 ms` (`80.6s`) |

---

## 6. Paired Failure Analysis & Scientific Interpretation

1. **Clear Negative Result for Unmodified `GraphLox v2.6` (`RepoIntelligenceEngine`)**:
   - On this 10-task Django pilot (not statistically powered), **Condition A (Conventional BM25) outperformed Condition B (Unmodified GraphLox v2.6)** on every downstream metric: valid diffs (`9/10` vs `5/10`), applied patches (`4/10` vs `0/10`), existing test suite passes (`3/10` vs `0/10`), prompt tokens (`2,647.5` vs `2,790.1`), and retrieval latency (`197 ms` vs `960 ms`).
2. **Direct Causal Link from Phase 1 Retrieval to Phase 6 Patch Application**:
   - **Why BM25 achieved `4/10` applied patches while GraphLox v2.6 achieved `0/10`**:
     - BM25 retrieves contiguous **60-line code chunks** with exact surrounding lines and higher file/symbol recall (`30.3%` vs `20.3%` file recall, `13.5%` vs `5.3%` symbol recall), giving `qwen2.5-coder:7b` both the right file AND sufficient contiguous context lines to emit `git apply`-compatible hunks.
     - Unmodified `RepoIntelligenceEngine` (`v2.6`) ranks nodes by unweighted symbol/path token overlap (missing body text, error strings, and IDF weighting), selects `4.5` files per 2K budget (vs `1.7` for BM25) with shorter fragmented snippets, and produces higher `validation_failure` (`4/10` vs `1/10`) and `patch_application_failure` (`5/10`) rates.
3. **Failure Taxonomy Separation**:
   - **Environment failure**: `1 / 20` (`django__django-10554`, `B_graphlox_v26` timed out at `300s`).
   - **Patch validation failure (hunk arithmetic)**: `5 / 20` (`1` BM25, `4` GraphLox v2.6).
   - **Patch application failure (context mismatch / wrong file)**: `10 / 20` (`5` BM25, `5` GraphLox v2.6).
   - **Test failure (applied cleanly, failed regression test)**: `1 / 20` (`django__django-11400`, BM25).
   - **Applied + Existing Tests Passed (`pass_to_pass`)**: `3 / 20` (`django__django-11333`, `django__django-12155`, `django__django-12406`, all BM25).

---

## 7. Integrity & Limitations

- **Frozen Research Integrity**: `11 / 11` protected checksums verified `EXACT MATCH` before and after Phase 6; zero changes made to ADCO v1.1, ADCO v1.2.1, Spec 37, or GraphLox v2.6 retrieval algorithms.
- **Limitations**: Small pilot size (`N = 10` tasks, single repository `django/django`, single `7B Q4_K_M` local CPU model, single `2,000`-token budget); held-out SWE-bench `test_patch` diffs were unavailable locally so Docker verification reflects existing module test suites (`pass_to_pass`).
- **Actionable Engineering Conclusion (for future authorized v2.7 work)**: Do not guess — the empirical evidence pinpoints the exact bottleneck in `RepoIntelligenceEngine`: wiring body-text BM25 + IDF + `LiteralIndex` + test-file demotion + contiguous snippet merging into `RepoIntelligenceEngine` is the single highest-leverage improvement needed before GraphLox's graph expansion can beat a strong BM25 baseline on real-world Django bugs.
