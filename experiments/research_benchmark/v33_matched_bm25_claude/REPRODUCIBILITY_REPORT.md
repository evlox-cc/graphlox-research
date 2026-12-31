# Reproducibility Report

- **Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`
- **Python Environment:** `.venv/bin/python` (`Python 3.12.16`, macOS `15.8.4`, Intel `x86_64`)
- **Docker:** Running; all 10 SWE-bench evaluation images verified present locally.
- **Exact Runner Script:** `experiments/research_benchmark/v33_matched_bm25_claude/run_matched_v33_eval.py`
  - Offline pre-gen: `.venv/bin/python -W ignore experiments/research_benchmark/v33_matched_bm25_claude/run_matched_v33_eval.py --phase pregen`
  - Live execution: `.venv/bin/python -W ignore experiments/research_benchmark/v33_matched_bm25_claude/run_matched_v33_eval.py --phase run`
  - Raw JSON export: `.venv/bin/python -W ignore experiments/research_benchmark/v33_matched_bm25_claude/run_matched_v33_eval.py --phase export`

## Post-Run Integrity & Governance Verification

| Check | Pre-Run | Post-Run |
|---|---|---|
| Original 41 protected checksums (`ADCO v1.1/v1.2.1`, Spec 37, `v2.8`–`v3.1`) | **41 / 41 OK** | **41 / 41 OK** |
| Frozen `v3.3.0-rc1` manifest (`V33_FROZEN_MANIFEST.json`) | **9 / 9 OK** | **9 / 9 OK** |
| Pre-`v3.3` locked `v3.2` workspace snapshot | **10 / 10 OK** | **10 / 10 OK** |
| 40-task Held-Out dataset accessed | **NO (UNTOUCHED)** | **NO (UNTOUCHED)** |
| Prompts / ground truth / task definitions modified | **NO** | **NO** |
| Secret leak scan (`sk-ant-` across all files in output dir) | **0 hits** | **0 hits** |
| Total API requests / errors / model fallbacks | — | **72 / 0 / 0** (`claude-sonnet-5-6`) |
| Exact cumulative spend vs \$2.50 hard cap | \$0.00 | **\$1.761942 / \$2.50** |

## Preserved Raw Artifacts
- `RAW_API_USAGE.json` + `api_usage_ledger.jsonl`
- `RAW_RETRIEVAL_RESULTS.json` + `serialized_prompts/` (20 pre-generated contexts)
- `RAW_PATCH_RESULTS.json` + `runs/` (20 complete per-run JSON records)
- `RAW_DOCKER_EVALUATION.json` + `docker_base_cache/`
- `shared_issue_analysis/` (10 shared Step 1 analyses)
- `pregen.log`, `live_run.log`
