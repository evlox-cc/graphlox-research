# Cost & Latency Report (`claude-sonnet-5-6`)

**Ledger:** `experiments/research_benchmark/v33_matched_bm25_claude/api_usage_ledger.jsonl`  
**Structured Summary:** `RAW_API_USAGE.json`  
**Pricing Applied:** \$2.00 / 1M input tokens, \$10.00 / 1M output tokens (output includes `thinking_tokens`).  
**Hard Authorized Ceiling:** **\$2.500000 USD** (safe stop \$2.480000 USD)  
**Actual Total Spent:** **\$1.761942 USD** (**70.5%** of hard cap; **\$0.738058** unspent margin!)

---

## 1. Exact API Expenditure Breakdown

| Category | Requests | Errors | Input Tokens | Output Tokens | Thinking Tokens | Cache R/W | Cost (USD) | API Wait (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shared Step 1 (`IssueAnalysis`, 10 tasks) | 10 | 0 | 7,340 | 5,872 | 661 | 0 / 0 | \$0.073400 | 50.2 |
| Dev — `bm25` (5 tasks) | 16 | 0 | 68,878 | 32,920 | 13,106 | 0 / 0 | \$0.466956 | 215.9 |
| Dev — `graphlox_v33` (5 tasks) | 14 | 0 | 75,389 | 30,425 | 12,133 | 0 / 0 | \$0.455028 | 196.6 |
| Val — `bm25` (5 tasks) | 16 | 0 | 69,593 | 23,611 | 11,387 | 0 / 0 | \$0.375296 | 166.8 |
| Val — `graphlox_v33` (5 tasks) | 16 | 0 | 71,996 | 24,727 | 12,346 | 0 / 0 | \$0.391262 | 173.2 |
| **TOTAL** | **72** | **0** | **293,196** | **117,555** | **49,633** | **0 / 0** | **\$1.761942** | **802.7** |

## 2. Cost per Arm & Cost per Resolved Task

| Arm | Arm-Only Spend (USD) | + Half Shared Step 1 (USD) | Mean Cost / Task | Official `RESOLVED` | **Cost / Resolved Task** |
|---|---:|---:|---:|---:|---:|
| **System A (`bm25`)** | \$0.842252 | \$0.878952 | \$0.0842 | 6 / 10 (60%) | **\$0.1404** (arm-only) / \$0.1465 (incl. Step 1) |
| **System B (`graphlox_v33`)** | \$0.846290 | \$0.882990 | \$0.0846 | **9 / 10 (90%)** | **\$0.0940** (arm-only) / \$0.0981 (incl. Step 1) |

- **Total arm-only spend difference:** **+\$0.004038 USD (+0.48%)** across 10 tasks — practically **identical total API cost**, while **cost per resolved task dropped by −33.0%** (`\$0.1404 → \$0.0940`)!
- **All 72 / 72 calls** returned exact model ID `claude-sonnet-5-6` with zero HTTP errors, zero retries, and zero fallbacks.

## 3. Retrieval & End-to-End Latency

| Split | Arm | Mean Retrieval Latency (ms) | Mean End-to-End Wall Time (s) |
|---|---|---:|---:|
| Development | `bm25` | 937 ms | 75.7 s |
| Development | `graphlox_v33` | 1,196 ms (+259 ms) | 89.5 s (+13.8 s) |
| Validation | `bm25` | 886 ms | 78.1 s |
| Validation | `graphlox_v33` | 1,230 ms (+344 ms) | 80.2 s (+2.1 s) |

GraphLox `v3.3` adds only **~260–344 ms** of local retrieval latency per task — negligible (~`0.4%`) relative to end-to-end coding/Docker runtime (`~80–90 s`).
