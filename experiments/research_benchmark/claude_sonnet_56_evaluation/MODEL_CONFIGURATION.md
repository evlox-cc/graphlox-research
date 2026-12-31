# Model Configuration & Anthropic Adapter Integration

**Experiment:** `claude_sonnet_56_evaluation`  
**Date:** 2026-12-29  
**Adapter File (Isolated):** `experiments/research_benchmark/claude_sonnet_56_evaluation/anthropic_budget_adapter.py`  
**Frozen Core Files Modified:** **0** (`src/graphlox/live_eval/providers.py`, `src/graphlox/live_eval/spending.py`, and all `v3.1` files remain 100% unchanged).

---

## 1. Verified Provider & Model Identity

| Parameter | Verified Value |
|---|---|
| Provider | Anthropic Messages API (`https://api.anthropic.com/v1/messages`, `anthropic-version: 2023-06-01`) |
| Credential Source | Environment variable `ANTHROPIC_API_KEY` (loaded from git-ignored `.env.local`, never logged) |
| Requested Model ID | `claude-sonnet-5-6` (confirmed present in `GET /v1/models`, 15 available models) |
| Returned Model ID (all 49 API calls) | **`claude-sonnet-5-6`** (`100%` exact match; **0** fallbacks or substitutions) |
| Phase 2 Connectivity Probe | `msg_011CiVtCiJp95RKfibTBEBgJ` — HTTP 200, `"OK"`, `21` in / `4` out, `2,307 ms`, \$0.000082 |
| Official Pricing (Standard Tier, Global) | **\$2.00 / 1M input tokens**, **\$10.00 / 1M output tokens** (cache write \$2.50/1M, cache read \$0.10/1M) |

---

## 2. Documented API Compatibility Adaptations (Strictly Inside Isolated Adapter)

Two Anthropic `claude-sonnet-5-6` API behaviors were verified experimentally during Phase 2 and Phase 5 and handled strictly inside `anthropic_budget_adapter.py` without modifying any frozen GraphLox prompt or orchestrator:

1. **Omission of deprecated `temperature` parameter (Phase 2 verification):**
   - Passing `"temperature": 0.0` returned `HTTP 400 invalid_request_error: "\`temperature\` is deprecated for this model."` (`req_011CiVtBNsjxPPEXPHUZ6zDT`).
   - Adapter omits `temperature` from the request payload.
2. **Adaptive thinking headroom (`effort: "low"`, `+2048` headroom tokens — Phase 5 verification):**
   - Passing `"thinking": {"type": "disabled"}` returned `HTTP 400 invalid_request_error: "\"thinking.type.disabled\" is not supported for this model. Use \"thinking.type.adaptive\" and to minimize thinking, set \"output_config.effort\" to \"low\"."` (`req_011CiVtPJuxL6Q4N3nAMJUuf`).
   - In the pre-fix Phase 4 pilot (`django__django-16256`, archived in `pilot_diagnostic_before_thinking_fix/`), `claude-sonnet-5-6` spent 100% of GraphLox's non-thinking `max_tokens` (`440` / `1280`) inside invisible `thinking` blocks and emitted empty visible text (`""`).
   - Adapter configures `"thinking": {"type": "adaptive"}`, `"output_config": {"effort": "low"}`, and sets `api_max_tokens = caller_max_tokens + 2048`, preserving frozen `v3.1` caller signatures and prompts 100% untouched while preventing empty thinking-only responses.

---

## 3. Budget Guard Configuration (Fail-Closed Pre-Call Enforcement)

- **Hard Credit Limit:** \$5.00 USD.
- **Safe Automatic Stop Cap:** **\$4.50 USD** (\$0.50 emergency reserve).
- **Per-Request Max Cap:** \$0.35 USD.
- **Pre-Call Check:** Before every HTTP call, estimates worst-case input tokens (`max(tiktoken * 1.25 + 64, len(prompt)//3)`) + full `api_max_tokens` output tokens at \$2/\$10 per 1M and raises `SpendingLimitExceededError` if `cumulative_spend + worst_case > \$4.50`.
- **Pre-Task Check:** Halts cleanly before starting a new task if remaining safe budget `< \$0.25`.
- **Unit Verification (Phase 3):** Verified guard raises `SpendingLimitExceededError` at \$4.50793 > \$4.50 and model lock rejects non-`claude-sonnet-5-6` IDs before any live benchmark task ran.
