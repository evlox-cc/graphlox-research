# API Usage, Token Accounting & Cost Report

**Experiment:** `claude_sonnet_56_evaluation`  
**Ledger File:** `experiments/research_benchmark/claude_sonnet_56_evaluation/api_usage_ledger.jsonl`  
**Model (Verified on 49 / 49 calls):** `claude-sonnet-5-6`  
**Pricing Applied:** \$2.00 / 1M input tokens, \$10.00 / 1M output tokens (output tokens include `thinking_tokens` as billed by Anthropic).

---

## 1. Campaign-Wide Totals vs \$5.00 Budget

| Accounting Line | API Calls | Input Tokens | Output Tokens (incl. Thinking) | Thinking Tokens | Actual Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Phase 2 Connectivity Probe (`msg_011CiVtCiJp95RKfibTBEBgJ`) | 1 | 21 | 4 | 0 | \$0.000082 |
| Phase 4 Pre-Fix Pilot Diagnostic (`django-16256`, before thinking headroom) | 5 | 15,187 | 4,600 | 4,160 | \$0.076374 |
| Phase 4–6 Clean Development Split (`5` tasks) | 21 | 74,385 | 37,112 | 15,287 | \$0.519890 |
| Phase 7 Unseen Validation Split (`5` tasks) | 22 | 81,353 | 30,262 | 13,351 | \$0.465326 |
| **TOTAL CAMPAIGN SPEND (ALL TRACKED CALLS)** | **49** | **170,946** | **71,978** | **32,798** | **\$1.061672** |

- **Hard Budget Ceiling:** \$5.000000 USD
- **Safe Stop Threshold:** \$4.500000 USD
- **Actual Total Spent:** **\$1.061672 USD** (**21.2%** of \$5.00 credit ceiling)
- **Remaining Safe Budget:** \$3.438328 USD (**\$3.938328** remaining of \$5.00 credits)
- **Untracked / Failed / Retried Calls:** 0 untracked calls; 0 HTTP 429/5xx errors; 0 budget overruns.

---

## 2. Per-Task Cost, Token & Latency Breakdown (10 Clean Evaluation Runs)

| Split | Task ID | API Calls | Input Tokens | Output Tokens | Wall Latency (s) | Clean Task Cost (USD) |
|---|---|---:|---:|---:|---:|---:|
| Dev | `django__django-16256` *(excl. \$0.0764 pre-fix)* | 5 | 17,536 | 10,552 | 83.3 | \$0.140592 |
| Dev | `matplotlib__matplotlib-24870` | 5 | 17,223 | 8,433 | 82.6 | \$0.118776 |
| Dev | `pydata__xarray-3993` | 5 | 20,256 | 7,472 | 251.5 | \$0.115232 |
| Dev | `pytest-dev__pytest-8399` | 3 | 10,008 | 4,703 | 33.3 | \$0.067046 |
| Dev | `scikit-learn__scikit-learn-10297` | 3 | 9,362 | 5,952 | 38.0 | \$0.078244 |
| Val | `astropy__astropy-8707` | 5 | 21,929 | 7,780 | 68.8 | \$0.121658 |
| Val | `django__django-13512` | 3 | 10,004 | 2,920 | 28.2 | \$0.049208 |
| Val | `matplotlib__matplotlib-25479` | 5 | 19,207 | 7,947 | 89.8 | \$0.117884 |
| Val | `psf__requests-1766` | 5 | 16,951 | 5,000 | 192.4 | \$0.083902 |
| Val | `pydata__xarray-3095` | 4 | 13,262 | 6,615 | 57.0 | \$0.092674 |
| **Mean (10 Clean Tasks)** | — | **4.30** | **15,573.8** | **6,737.4** | **92.3 s** | **\$0.098522** |
| **Total (10 Clean Tasks)** | — | **43** | **155,738** | **67,374** | **923.1 s** | **\$0.985216** |

---

## 3. Cost Projection for Larger Evaluations

Based on the measured clean mean of **\$0.0985 / task** (min \$0.0492, max \$0.1406) on `claude-sonnet-5-6` with `v3.1` Combined (`max_revisions=2`, `effort="low"`):

| Benchmark Scale | Expected Cost (@ \$0.0985/task) | Conservative Budget w/ 1.5× Margin |
|---|---:|---:|
| 40-task Held-Out Evaluation (1 arm) | ~\$3.94 | ~\$5.91 |
| 80-task Full SWE-bench Dataset (1 arm) | ~\$7.88 | ~\$11.82 |
| 80-task × 2-arm comparison (BM25 vs GraphLox `v3.1`) | ~\$15.76 | ~\$23.64 |
| 640-run Phase 4 Matrix (80 × 4 arms × 2 budgets, 1-shot) | ~\$22–\$35 *(fewer calls/run)* | ~\$45.00 |
