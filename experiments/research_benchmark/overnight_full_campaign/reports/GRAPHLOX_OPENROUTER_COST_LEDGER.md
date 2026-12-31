# GraphLox Overnight Campaign — OpenRouter Cost Ledger & Billing Status

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Paid Evaluation Status**: **`BLOCKED — BILLING (HTTP 402 Payment Required)`**

## 1. Authorized Budget Policy

| Parameter | Value |
|---|---|
| Provider | OpenRouter (`https://openrouter.ai/api/v1/chat/completions`) |
| Primary Model | `anthropic/claude-sonnet-5.6` (`allow_fallbacks = false`) |
| Comparison Model | `deepseek/deepseek-v3.2` (`allow_fallbacks = false`) |
| Hard Campaign Cap | \$20.00 USD |
| Internal Stop Threshold | \$18.00 USD |
| Emergency Reserve | \$2.00 USD |
| Secret Hygiene | `OPENROUTER_API_KEY` read strictly from environment; zero keys written to disk or logs |

## 2. Reconciled Spending Ledger (`cost/cost_ledger.jsonl`)

| Timestamp (UTC) | Stage | Model ID | Prompt Tokens | Completion Tokens | HTTP Status | Actual Cost (USD) | Notes |
|---|---|---|---:|---:|---:|---:|---|
| Pre-campaign test | Connection test | `anthropic/claude-sonnet-5.6` | 15 | 8 | 200 | \$0.000076 | Prior minimal connectivity check |
| 2026-12-27T20:35Z | Preflight probe | `deepseek/deepseek-v3.2` | 15 | 8 | 200 | \$0.000003 | Minimal 8-token availability verification |
| 2026-12-27T20:36Z | Dev coding run 1 (`astropy__astropy-13398`) | `anthropic/claude-sonnet-5.6` | — | — | **402** | \$0.000000 | **Blocked by OpenRouter credits limit** |
| **Total Campaign Spend** | — | — | — | — | — | **\$0.000003** | **Total incl. prior test: \$0.000079** |

## 3. Exact Billing Blocker (`cost/billing_blocker_402.json`)

Account inspection via `GET https://openrouter.ai/api/v1/key` revealed:
- `limit`: `50` (key spending limit)
- `is_free_tier`: `true`
- `total_credits`: `0.00` USD

When the harness sent the very first full coding-task request (`astropy__astropy-13398`, `4,000`-token context + `max_tokens=2048`), OpenRouter immediately rejected it with:
- **HTTP Status**: `402 Payment Required`
- **Limit Source**: `openrouter_credits`
- **Message**: `"This request's maximum cost exceeds your available credits. Add credits, or lower max_tokens or prompt size."`

## 4. Safety & Budget Compliance Confirmation

Per **Part 2.1 (Budget Protection)** and **Part 18 (Failure & Stopping Policy)**:
1. **ALL paid OpenRouter calls were stopped immediately** upon receiving HTTP 402.
2. **Zero retries** were attempted on the failed paid call.
3. **Zero credits were purchased** and **zero billing/account settings were modified**.
4. **Total campaign expenditure**: **\$0.000003 USD** (well below the \$18.00 stop threshold and \$20.00 hard cap; \$19.999997 remaining of authorized budget ceiling).
5. The campaign pivoted cleanly to complete **all local, free, retrieval-only (`1,600` runs across `80` tasks × `12` repos), isolated `v2.8` engineering, `560`-run ablation, repeated scalability, formal statistical, and local free Ollama (`qwen2.5-coder:7b`) + official SWE-bench Docker `test_patch` evaluations**.
