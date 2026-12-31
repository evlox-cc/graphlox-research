# GraphLox Overnight Campaign — Model Evaluation Report

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `model_evaluation/ollama_dev_10_results.csv`, `model_evaluation/ollama_dev_10_summary.json`, `model_evaluation/ollama_dev_10/*.json`, `cost/billing_blocker_402.json`

## 1. Two-Track Model Evaluation Summary

### Track A — Hosted Frontier Models via OpenRouter (`BLOCKED — BILLING`)

- **Configured Models**: Primary `anthropic/claude-sonnet-5.6` and Comparison `deepseek/deepseek-v3.2` (`allow_fallbacks = false`, `temperature = 0.0`, `top_p = 1.0`, `seed = 42`, `max_tokens = 2048`).
- **Status**: **`BLOCKED — BILLING (HTTP 402 Payment Required)`** on the very first real coding task (`astropy__astropy-13398`, `limit_source: openrouter_credits`, account `total_credits = $0.00`).
- **Action Taken**: Stopped all paid inference immediately per Part 2.1 & Part 18 (`$0.000003` campaign spend; `$0.000079` cumulative incl. pre-campaign smoke check; zero credits purchased).

### Track B — Local Free Coding Model (`qwen2.5-coder:7b`) + Official SWE-bench `test_patch` Docker Verification (`COMPLETED — 30 RUNS`)

- **Model**: `qwen2.5-coder:7b` (`Q4_K_M`, Ollama local CPU, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`)
- **Dataset**: **10 stratified Development tasks** spanning **10 distinct repositories** (`astropy`, `django`, `matplotlib`, `seaborn`, `requests`, `xarray`, `pylint`, `pytest`, `scikit-learn`, `sphinx`)
- **Conditions (3, randomized paired order per task)**: `A_bm25_baseline`, `C_graphlox_v27`, `D_graphlox_v28` (`2,000`-token budget, identical system prompt and generation settings)
- **Verification**: Isolated git worktree application + official SWE-bench Docker image applying **BOTH** model patch AND official held-out `test_patch` (`resolved_official_f2p`).

## 2. Aggregate Results (`30` Local Model Runs across `10` Repositories)

| Condition | Context Tokens | File Recall | File F1 | Symbol Recall | Extracted | Valid Diffs | Applied | Official Docker Run | Official `fail_to_pass` Resolved | Mean Gen Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_bm25_baseline` | 1,902.9 | 23.33% | 0.2233 | 13.25% | 10/10 | 7/10 | 1/10 | 1/10 | **0/10 (0%)** | 102.8 s |
| `C_graphlox_v27` | 1,912.8 | 30.83% | 0.2419 | 13.93% | 10/10 | 5/10 | 1/10 | 1/10 | **0/10 (0%)** | 93.4 s |
| **`D_graphlox_v28`** | 1,917.1 | **45.83%** | **0.3552** | **18.93%** | 10/10 | 4/10 | 0/10 | 0/10 | **0/10 (0%)** | **90.9 s** |

## 3. Per-Task Outcomes (`10` Repositories)

| Task ID | Repo | BM25 (Rec / Outcome) | v2.7 (Rec / Outcome) | v2.8 (Rec / Outcome) |
|---|---|---|---|---|
| `astropy__astropy-13398` | `astropy` | 0% / `test_failure` (applied, failed official F2P) | 25% / `patch_application_failure` | **25%** / `patch_application_failure` |
| `django__django-16256` | `django` | 50% / `patch_application_failure` | 50% / `validation_failure` | **50%** / `validation_failure` |
| `matplotlib__matplotlib-24870` | `matplotlib` | 0% / `patch_application_failure` | 0% / `validation_failure` | **100%** / `validation_failure` |
| `mwaskom__seaborn-3187` | `seaborn` | 0% / `validation_failure` | 0% / `patch_application_failure` | 0% / `patch_application_failure` |
| `psf__requests-1921` | `requests` | 0% / `patch_application_failure` | 0% / `patch_application_failure` | 0% / `validation_failure` |
| `pydata__xarray-3993` | `xarray` | 50% / `patch_application_failure` | 50% / `patch_application_failure` | **100%** / `patch_application_failure` |
| `pylint-dev__pylint-4551` | `pylint` | 0% / `patch_application_failure` | 0% / `validation_failure` | 0% / `validation_failure` |
| `pytest-dev__pytest-8399` | `pytest` | 0% / `validation_failure` | 50% / `test_failure` (applied, failed official F2P) | **50%** / `patch_application_failure` |
| `scikit-learn__scikit-learn-10297` | `sklearn` | 100% / `validation_failure` | 100% / `validation_failure` | **100%** / `validation_failure` |
| `sphinx-doc__sphinx-10673` | `sphinx` | 33% / `patch_application_failure` | 33% / `validation_failure` | 33% / `validation_failure` |

## 4. Honest Scientific Conclusion on Downstream Task Resolution

1. **Retrieval Improvement Confirmed, Downstream Resolution Still Unproven**: `D_graphlox_v28` nearly **doubled** file recall (`45.83%` vs BM25 `23.33%`) and achieved `100%` gold-file recall on 3 of 10 multi-repo tasks at just `2,000` tokens. However, **zero tasks (`0/30` runs)** were officially resolved under `qwen2.5-coder:7b` (`Q4_K_M`) + raw unified-diff generation.
2. **Model Capability & Patch-Interface Bottleneck**: Even when handed `100%` of the exact verbatim gold files (`matplotlib-24870`, `xarray-3993`, `scikit-learn-10297`), `qwen2.5-coder:7b` failed raw unified-diff hunk arithmetic (`14/30`) or exact line-context alignment (`14/30`).
3. **Strict Honesty**: Because paid frontier models (`Claude Sonnet`, `DeepSeek V3.2`) were blocked by OpenRouter HTTP 402 billing and local `7B` hit `0%` official resolution across all arms, **we do NOT claim that GraphLox improves downstream SWE-bench task resolution yet**. Proving downstream resolution requires either funding the OpenRouter frontier-model evaluation or pairing GraphLox with a structured search/replace edit interface.
