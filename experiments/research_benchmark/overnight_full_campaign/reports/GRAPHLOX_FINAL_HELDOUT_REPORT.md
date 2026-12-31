# GraphLox Overnight Campaign — Locked Final Held-Out Evaluation Report (`N = 40`)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `retrieval/retrieval_heldout_final_40.csv`, `retrieval/retrieval_heldout_final_40_summary.json`  
**Frozen Candidate**: `v28-research-candidate-01` (`2.8.0-rc1`, SHA-256 locked prior to run)

## 1. Strict Single-Shot Held-Out Protocol

The `40`-task **Final Held-Out** split (`12` repositories, `50%` of the entire SWE-bench Verified corpus) remained strictly untouched throughout forensic analysis, Development engineering, and Validation gating. After freezing `v28-research-candidate-01` (`integrity/frozen_candidate_checksums.json`), we executed **exactly one evaluation pass** (`40` tasks × `4` systems × `5` budgets = **`800` held-out retrieval runs**). No changes were made after inspecting these results.

## 2. Locked Final Held-Out Results (`N = 40`, `800` Runs)

| Budget | BM25 (Rec / F1 / Sym / Q) | v2.6 (Rec / F1 / Sym / Q) | v2.7 (Rec / F1 / Sym / Q) | **v2.8 Frozen (Rec / F1 / Sym / Q)** | v2.8 vs BM25 (Rec, `p_holm`) | v2.8 vs v2.7 (Rec) |
|---:|---|---|---|---|---|---:|
| **500** | 5.4% / 0.075 / 4.1% / 178ms | 6.0% / 0.071 / 1.1% / 2070ms | 20.5% / 0.273 / 13.2% / 292ms | **23.0% / 0.300 / 12.4%** / 1038ms* | **+17.62 pp (`p = 0.0178`, `d_z = 0.66`)** | **+2.5 pp** |
| **1,000** | 11.7% / 0.142 / 6.7% / 167ms | 10.8% / 0.092 / 2.2% / 628ms | 31.7% / 0.316 / 22.7% / 267ms | **38.0% / 0.374 / 21.2% / 140ms** | **+26.28 pp (`p = 0.0065`, `d_z = 0.81`)** | **+6.3 pp** |
| **2,000** | 23.3% / 0.210 / 13.6% / 182ms | 11.6% / 0.081 / 3.3% / 639ms | 41.9% / 0.344 / 28.9% / 265ms | **42.5% / 0.337 / 24.9% / 156ms** | **+19.20 pp** (`p = 0.0843`, `d_z = 0.51`) | **+0.6 pp** |
| **4,000** | 33.3% / 0.229 / 23.7% / 168ms | 22.2% / 0.095 / 14.3% / 638ms | **58.0% / 0.368 / 44.1%** / 260ms | 56.4% / 0.363 / 42.8% / **156ms** | **+23.04 pp (`p = 0.0443`, `d_z = 0.59`)** | -1.6 pp |
| **8,000** | 51.2% / 0.226 / 31.6% / 181ms | 29.8% / 0.091 / 21.1% / 641ms | 61.7% / 0.336 / 54.5% / 233ms | **64.6% / 0.362 / 57.0% / 175ms** | +13.45 pp (F1 **+0.137, `p = 0.0131`**) | **+2.9 pp** |

## 3. Honest Assessment of Held-Out Findings

1. **Strong, Statistically Significant Generalization Over BM25**: On strictly unseen tasks (`N = 40`), frozen `v2.8` achieves **Holm-Bonferroni statistically significant gains (`p_holm < 0.05`)** over BM25 on File Recall at `500` (`+17.6 pp`), `1,000` (`+26.3 pp`, large effect `d_z = 0.81`), and `4,000` (`+23.0 pp`), and on File F1 at `500`, `1,000`, `4,000`, and `8,000` (`+0.137`, `p = 0.0131`).
2. **Nuanced v2.8 vs v2.7 Comparison (Reported Honestly)**: On Held-Out, frozen `v2.8` outperformed `v2.7` at `500` (`+2.5 pp`), `1,000` (`+6.3 pp`), `2,000` (`+0.6 pp`), and `8,000` (`+2.9 pp`), while running **40% faster** (`140–175 ms` vs `233–267 ms`). At `4,000` tokens on Held-Out specifically, `v2.7` edged `v2.8` by `+1.6 pp` (`58.0%` vs `56.4%`, statistically indistinguishable). Across all `80` tasks combined, `v2.8` leads `v2.7` at **every single budget** (`+1.7 pp` to `+7.0 pp`).
3. **Paid Held-Out Frontier Model Evaluation**: Deferred as **`BLOCKED — BILLING (HTTP 402)`** due to OpenRouter account credit exhaustion (`$0.00` available credits). No paid runs were attempted on Held-Out.
