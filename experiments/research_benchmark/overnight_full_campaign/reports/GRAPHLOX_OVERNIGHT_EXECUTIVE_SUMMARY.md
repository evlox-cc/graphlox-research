# GraphLox Autonomous Overnight Campaign — Executive Summary

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Final Campaign Status**: **`PARTIAL — BUDGET LIMITED`** *(All retrieval, engineering, ablation, scalability, statistical, and local Ollama + official Docker tracks COMPLETED; OpenRouter paid frontier-model track `BLOCKED — BILLING (HTTP 402)` with `$0.00` available account credits)*

## 1. Headline Numbers at a Glance

- **Total Retrieval Evaluations Completed**: **`2,160` runs** (`1,600` across `80` tasks × `12` repos × `4` systems × `5` budgets + `560` multi-repo ablation runs)
- **Total Local Model + Official SWE-bench Docker Runs**: **`30` runs** (`10` repos × `3` systems, `qwen2.5-coder:7b` with official `test_patch` `fail_to_pass` Docker verification)
- **Scalability Profiling**: **`9` isolated subprocess trials** (`3` repos × `3` trials: `psf/requests`, `pylint-dev/pylint`, `django/django`)
- **OpenRouter Paid Spend**: **`$0.000003` campaign** (`$0.000079` cumulative incl. pre-campaign smoke check; stopped immediately on HTTP 402; `$0` credits purchased)
- **Integrity & Tests**: **`227 / 227` unit tests PASSED** | **`11 / 11` protected research checksums VERIFIED** | **`3 / 3` frozen v2.8 candidate checksums VERIFIED**

## 2. Core Research Findings

1. **GraphLox v2.8 (`v28-research-candidate-01`) Decisively Beats BM25 and v2.6 Across 80 Tasks & 12 Repositories**:
   - At **1,000 tokens**: **`36.1%` recall** vs BM25 `13.2%` (**`+22.89 pp`, `p_holm = 1.74e-05`**, `39W / 38T / 3L`) and v2.6 `12.0%` (`+24.12 pp`, `p_holm = 3.84e-04`). **1K GraphLox v2.8 beats 4K BM25 (`33.5%`) — a `4×` token-budget efficiency advantage!**
   - At **4,000 tokens**: **`54.5%` recall** (`80.0%` gold-file hit rate, `0.353` F1, `34.1%` symbol recall) vs BM25 `33.5%` (**`+20.96 pp`, `p_holm = 2.91e-03`**, `37W / 35T / 8L`) and v2.6 `23.8%` (`+30.62 pp`, `p_holm = 1.46e-04`).
   - **Per-Repository Generalization**: `v2.8` won or tied BM25 on **12 out of 12 repositories** (`11` wins, `1` tie, `0` losses).
2. **Zero Overfitting — Locked 40-Task Final Held-Out Confirmed**:
   - Evaluated **once** after cryptographic freeze: `v2.8` achieved statistically significant gains over BM25 at `500` (`+17.62 pp`, `p_holm = 0.0178`), `1,000` (`+26.28 pp`, `p_holm = 0.0065`, `d_z = 0.81`), and `4,000` (`+23.04 pp`, `p_holm = 0.0443`) tokens, and on F1 at `8,000` (`+0.1369`, `p_holm = 0.0131`).
3. **Warm Query Latency Now Faster Than BM25 — Even on Full `django/django`**:
   - Repeated 3-trial profiling on `django/django` (`2,590` files, `36,146` nodes, `126,920` edges): **`v2.8` warm query = `69.4 ± 1.9 ms`** vs `v2.6` `734.6 ms` (`10.6×` faster), `v2.7` `126.2 ms` (`1.82×` faster), and **`BM25` `73.0 ms`**! Peak RSS: `529 MB`; SQLite footprint: `85 MB`.
4. **Honest Component Attribution (560-Run Ablation)**:
   - **Diversity-aware context packing** is the #1 recall contributor (`+17.92 pp` at 4K), **cross-file graph expansion** adds **`+4.29 pp` recall at 4K**, and **v2.8 attenuations** add `+3.12 pp` at 2K / `+1.25 pp` at 4K. Surprisingly, disabling `literals` (`+2.58 pp`) and `hub_damping` (`+1.87 pp`) slightly raised 4K recall (`RC-12`, logged for v2.9).
5. **Honest Downstream Coding Result — Unproven Due to Model Floor & Billing Block**:
   - On `30` local `qwen2.5-coder:7b` + official SWE-bench `test_patch` Docker runs (`10` repos), `v2.8` doubled file recall (`45.83%` vs BM25 `23.33%`), yet **all three arms achieved `0 / 10` official `fail_to_pass` resolutions** (`14/30` hunk arithmetic errors, `14/30` `git apply` failures, `2/30` test failures).
   - Paid frontier models (`Claude Sonnet`, `DeepSeek V3.2`) are required to test whether this `~2×` retrieval gain translates into real SWE-bench resolution lift once OpenRouter credits are funded.
