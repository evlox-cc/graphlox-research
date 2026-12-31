# Stage 12 — Independent Audit Report

> **Date:** `2026-12-23T15:06:30+0530`  
> **Scope:** Independent recomputation and governance audit of `phase4_imac_qwen7b_640_p0_validated` (`N = 640`).

## 1. Independent Verification Checklist

| Audit Item | Verified Evidence | Status |
|---|---|---|
| **Protocol SHA-256** | `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` (exact match) | **PASS** |
| **Manifest SHA-256** | `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` (exact match) | **PASS** |
| **Unique Cell Completeness** | `640` JSONL lines, `640` unique `(task_id, arm, budget)` cells, `0` duplicates, `0` missing | **PASS** |
| **Model & Frozen Settings** | `ollama / qwen2.5-coder:7b` (`Q4_K_M`, `dae161e27b0e`), `T=0.0`, `top_p=1.0`, `seed=42`, `num_ctx=8192`, `max_tokens=2048`, `timeout=180s`, `keep_alive=0` | **PASS** |
| **Official SWE-bench Validation** | P0 `SubprocessDockerRunner(require_test_patch=True)` applied official `SWE-bench_Verified` `test_patch` (`80/80`) + conda `testbed` + SymPy `bin/test` fallback; verified by `4/4` negative controls (FAIL) and `2/2` gold-patch positive controls (PASS) | **PASS** |
| **Billing Integrity** | `0` non-zero billed runs (`$0.00`, `local_ollama_zero_billing`) | **PASS** |
| **Evaluation-Label Leakage** | `0` references to `expected_files_evaluation_only` / `expected_symbols_evaluation_only` in retrieval/agent code | **PASS** |
| **Intent-to-Treat Failure Preservation** | All `488` patch-apply failures, `38` test failures, `112` timeouts, and `2` infra errors preserved (`task_success = 0`, zero dropped) | **PASS** |
| **Historical Preservation** | Original `phase4_imac_qwen7b_640/` (`593` rows) and backup `backups/phase4_imac_qwen7b_640_20261223_115911/` (`18 MB`) untouched | **PASS** |
| **Source Code Diffs vs `HEAD` (`efcfc157`)** | Only 3 approved files modified: `providers.py` (`+1` line `keep_alive: 0`), `docker_runner.py` (P0 `test_patch` + conda + SymPy `bin/test`), `test_docker_store_orchestrator_cli.py` (P0 regression test). Zero changes to ADCO algorithms or frozen docs. | **PASS** |

## 2. Scientific Interpretation & Limitations

- **Supported Conclusions:**
  1. `adco_v1_2_1` achieves `100.0%` strict token budget compliance (`160/160`), `100.0%` 1-hop mandatory dependency completeness (`tier2_complete_ratio = 1.0000`, `p < 1e-13` vs `bm25_flat`, `p < 1e-4` vs `adco_v1_1`), and the **highest gold-file retrieval hit rate** (`81.2%` at `B=4000`, `70.0%` at `B=1000`).
  2. P0 remediation eliminated a critical false-positive Docker validation bug that had previously misclassified `6` no-op/wrong-file `bm25_flat` patches as `passed` and `6` `sympy` runs as `container_startup_failed`.
- **Unsupported / Floor-Confounded Hypotheses:**
  1. Primary binary resolve-rate superiority (`P1`) is **not supported** under single-turn CPU-only `qwen2.5-coder:7b` (`0 / 640` resolved across all arms) due to severe 7B unified-diff formatting limits (`76.3%` `git apply` failure) and CPU-only `180 s` timeout attrition (`17.3%`, reaching `30.7%` on `adco_v1_2_1 @ B=4000`).
  2. Testing `P1` without a model-capability floor requires repeating the live 640-run evaluation with a frontier commercial coding model (`research/36` §5 Option C) or GPU-hosted stronger model using the now-validated P0 Docker harness.
