# GraphLox — Phase 4 Live Core Readiness Audit

**Date**: 2026-12-25  
**Frozen Protocol**: `research/37_phase_4_preregistered_experiment_protocol.md` (`SHA-256: 28ed2633...0fcc8`)  
**Frozen Manifest**: `research/datasets/phase_4_dataset_manifest.json` (`SHA-256: feefd925...f144a`, `80` held-out SWE-bench Verified tasks)

## 1. Frozen Phase 4 Live Core Requirements (Verified from Spec 37)
- **Core Arms (4)**: `bm25_flat`, `aider_repomap_style`, `adco_v1_1`, `adco_v1_2_1`
- **Budgets (2)**: `B ∈ {1000, 4000}` (`tiktoken cl100k_base`)
- **Run Matrix**: `4 arms × 2 budgets × 80 tasks = 640` paired deterministic runs (`temp=0.0`, `top_p=1.0`, `seed=42`, `max_tokens=2048`, `num_ctx=8192`, `timeout=180s`).
- **Validation**: Official SWE-bench Docker images with `swebench_test_patches.json` (`80/80` verified), conda `testbed` activation, `FAIL_TO_PASS` + `PASS_TO_PASS` green.
- **Primary Endpoints**: `P1` (`adco_v1_2_1` vs `adco_v1_1`, McNemar, Holm $\alpha=0.025/0.05$) and `P2` (`adco_v1_2_1` vs `bm25_flat`, resolve rate non-inferiority + `tier2_complete_ratio` Wilcoxon).

## 2. Historical Local Execution Status (`2026-12-23`)
A full `640/640` local run (`phase4_imac_qwen7b_640_p0_validated`, `ollama / qwen2.5-coder:7b`) already completed on Dec 23 with the P0-fixed Docker runner:
- **Outcome**: **`0 / 640` resolved** (`488` `patch_apply_failed`, `112` timeouts, `38` `test_failed`, `2` infra) due to the local 7B CPU model capability floor.
- **Retrieval Result**: `adco_v1_2_1` achieved `100%` budget compliance, `1.0000` `tier2_complete_ratio` (`p < 1e-13` vs `bm25_flat`), and highest gold-file hit rate (`81.2%` @ 4K vs `67.5%` `bm25_flat`).

## 3. Harness & Model Confounder Assessment (`src/graphlox/live_eval/agent.py`)
- **Patch Interface**: Currently supports **single-turn raw unified diff extraction only** (`extract_unified_diff`). Does **not** yet implement a structured JSON search/replace patch interface or multi-operation edit tool.
- **Failure Separation**: `schema.py` / `orchestrator.py` distinguish `completed`, `patch_apply_failed`, `test_failed`, `timeout`, `api_error`, and `container_error`, plus `usage_drop` and gold-file hit rate — sufficient to separate retrieval misses from `patch_apply_failed` / `test_failed`, though raw diffs inflate `patch_apply_failed` on weak models.
- **Pre-Provisioned Local Assets**: All `80` SWE-bench snapshots exist at `/Users/asifrec/phase4_swebench_snapshots`; `270 GiB` free disk; `16 GB` RAM (`iMac19,1`).

## 4. Exact Blockers Preventing a New Frontier-Model 640-Run Execution
1. **Docker Daemon Stopped**: `docker info` fails (`Cannot connect to unix:///Users/asifrec/.docker/run/docker.sock`). Docker Desktop must be started.
2. **No Commercial API Key Provisioned / No Budget Approval**: Neither `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, nor `GEMINI_API_KEY` is exported in the environment, and API spend is not yet approved.
3. **Uncommitted Working Tree**: `adco_v121` optimizations and `live_eval` P0 fixes are uncommitted (`HEAD = efcfc15`). Must be cleanly committed before launching a formal reproducible run.
4. **Resume Semantics Quirk (`store.py`)**: `completed_run_keys()` skips only `COMPLETED`, not `TIMED_OUT` (risks silently retrying timeouts on resume unless guarded).
5. **Single-Turn Raw Diff Interface**: Recommended to run a 10-task oracle/smoke pilot with the chosen frontier model first to confirm `< 10%` `patch_apply_failed` rate before launching all 640 runs.
