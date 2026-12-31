# GraphLox — Practical Phase 4 Frontier Execution Plan (640 Runs)

**Date**: 2026-12-25  
**Status**: Planning Document Only (Zero resources provisioned; zero live calls executed)

## 1. Verified Requirements vs Estimates

| Dimension | Verified Requirement (Spec 37) | Estimate for Frontier 640-Run Execution |
|---|---|---|
| **Run Matrix** | `4 arms × 2 budgets {1000, 4000} × 80 tasks = 640` runs | Sequential (`concurrency=1`) or `concurrency=2` for API |
| **Model** | Frontier coding model (`claude-sonnet-4-20250514` or `gpt-4.1-2025-04-14`), `temp=0.0`, `seed=42`, `max_tokens=2048` | Target `>= 35–45%` resolve rate on 10-task pilot |
| **Input Tokens (640 runs)** | `320` runs @ `~1,400` in_tok + `320` runs @ `~4,600` in_tok | **~1.92M input tokens** total |
| **Output Tokens (640 runs)** | Up to `2,048` max_tokens/run (typical `~600–900` tok/run) | **~0.50M output tokens** total |
| **Estimated API Cost** | Exact provider-billed USD recorded per run | **~$13–$18 USD** (Sonnet 4 @ ~$3/1M in, $15/1M out) or **~$8–$12 USD** (GPT-4.1) |
| **Wall-Clock Runtime** | Per-run retrieval (`~1.5s` optimized v1.2.1) + API (`~8–15s`) + Docker test (`~10–30s`) | **~4–6 hours** at `concurrency=1` (vs 30+ hours on local CPU) |
| **Disk & RAM** | `80` pre-cached snapshots (`/Users/asifrec/phase4_swebench_snapshots`), `270 GiB` free, `16 GB` RAM | Sufficient (`concurrency=1` keeps Docker + Python `< 8 GB` RAM) |

## 2. Step-by-Step Execution Protocol
1. **Git Hygiene Gate**: Commit verified P0 Docker fixes + ADCO v1.2.1 engineering optimizations on a clean branch; verify `pytest tests/unit/` passes `100%` and protected checksums match.
2. **Infrastructure Preflight**: Start Docker Desktop; verify `docker info` and run 2 positive + 2 negative SWE-bench control containers.
3. **10-Task Capability & Cost Pilot (Hard Stop Gate)**: Run 10 representative tasks (`40` runs, est. `~$1 USD`) with the chosen frontier model. **Abort** if resolve rate `< 25%` or `patch_apply_failed > 25%` (which would indicate a structured edit tool is needed before spending full budget).
4. **Hard Cost-Control Guard**: Configure provider API key with a hard account/project spending cap (e.g. `$25 USD`) and checkpoint every run to `research/phase4_execution/live_runs/phase4_imac_frontier_640/records.jsonl`.
5. **Full 640-Run Execution**: Run randomized (`seed=42`) 640-cell matrix sequentially (`concurrency=1`) with pre-cell `docker.check_docker()` health check and no silent retries.
6. **Statistical Analysis & Gate Evaluation**: Run frozen `analysis.py` (Cochran's Q, exact McNemar + Holm-Bonferroni for `P1`/`P2`, Wilcoxon + Cliff's $\delta$ for `tier2_complete_ratio`, 10,000-sample paired bootstrap 95% CIs, and Spec 37 §6 falsification check).
