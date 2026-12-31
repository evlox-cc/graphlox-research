# Stage 11 — Statistical Analysis & Results Report (`N = 640`)

> **Date:** `2026-12-23T15:06:00+0530`  
> **Experiment ID:** `phase4_imac_qwen7b_640_p0_validated`  
> **Raw Records:** `research/phase4_execution/live_runs/phase4_imac_qwen7b_640_p0_validated/records.jsonl` (`640` unique cells, `0` missing, `0` duplicates)  
> **Machine-Readable Analysis:** `research/phase4_execution/stage11_analyze_output.json` (`10,000` paired bootstrap resamples, `seed=42`)  
> **Ledger CSV:** `research/phase4_execution/PHASE4_RUN_LEDGER.csv` (`640` rows)  
> **Model & Billing:** `ollama / qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`, `$0.00` `local_ollama_zero_billing`)

---

## 1. Outcome Distribution by Retrieval Arm & Budget (`N = 80` Tasks per Cell)

| Arm | Budget `B` | `n` | Resolved (`pass`) | `test_failed` | `patch_apply_failed` | Timeouts (`prov` / `test`) | Infra Errors | Strict Budget Compliance | `tier2_complete_ratio` | Gold-File Hit Rate | Mean File F1 | Avg Context Toks | Avg Retrieval (ms) | Avg Inference (s, non-TO) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_flat` | `1000` | `80` | `0` (`0.0%`) | `10` | `65` | `5` (`4` / `1`) | `0` | `80/80` (`100%`) | `0.0893` | `50/80` (`62.5%`) | `0.2653` | `983` | `20,770.9` | `79.2` |
| `bm25_flat` | `4000` | `80` | `0` (`0.0%`) | `16` | `49` | `15` (`15` / `0`) | `0` | `80/80` (`100%`) | `0.2269` | `54/80` (`67.5%`) | `0.2234` | `3,984` | `9,842.6` | `144.3` |
| `aider_repomap_style` | `1000` | `80` | `0` (`0.0%`) | `0` | `71` | `8` (`8` / `0`) | `1` | `80/80` (`100%`) | `1.0000` | `42/80` (`52.5%`) | `0.2546` | `721` | `15,380.5` | `66.3` |
| `aider_repomap_style` | `4000` | `80` | `0` (`0.0%`) | `0` | `61` | `19` (`19` / `0`) | `0` | `80/80` (`100%`) | `1.0000` | `51/80` (`63.8%`) | `0.1783` | `3,392` | `10,179.9` | `127.8` |
| `adco_v1_1` | `1000` | `80` | `0` (`0.0%`) | `1` | `71` | `8` (`8` / `0`) | `0` | `80/80` (`100%`) | `0.7485` | `54/80` (`67.5%`) | `0.2001` | `978` | `37,313.4` | `76.0` |
| `adco_v1_1` | `4000` | `80` | `0` (`0.0%`) | `2` | `57` | `21` (`21` / `0`) | `0` | `80/80` (`100%`) | `0.9354` | `57/80` (`71.2%`) | `0.1626` | `3,891` | `56,680.8` | `145.9` |
| `adco_v1_2_1` | `1000` | `80` | `0` (`0.0%`) | `2` | `69` | `9` (`9` / `0`) | `0` | `80/80` (`100%`) | **`1.0000`** | **`56/80` (`70.0%`)** | `0.2328` | `981` | `30,513.7` | `82.8` |
| `adco_v1_2_1` | `4000` | `80` | `0` (`0.0%`) | `7` | `45` | `27` (`27` / `0`) | `1` | `80/80` (`100%`) | **`1.0000`** | **`65/80` (`81.2%`)** | `0.1956` | `3,896` | `40,146.3` | `147.1` |

---

## 2. Primary Pre-Registered Endpoints & Hypothesis Tests

1. **Omnibus Multi-Arm Binary Test (Cochran's Q):** All 4 arms achieved `0 / 80` resolved at both `B = 1000` and `B = 4000` (`Q = 0.0`, `p = 1.0`, zero discordant pairs).
2. **Primary Endpoint P1 (`adco_v1_2_1` vs. `adco_v1_1` Binary Resolve Rate):**
   - `B = 1000`: `0/80` vs. `0/80` (`Δ = 0.0 pp`, 95% bootstrap CI `[0.0, 0.0]`, exact McNemar `p = 1.0`, Holm-adjusted `p = 1.0`).
   - `B = 4000`: `0/80` vs. `0/80` (`Δ = 0.0 pp`, 95% bootstrap CI `[0.0, 0.0]`, exact McNemar `p = 1.0`, Holm-adjusted `p = 1.0`).
3. **Primary Endpoint P2 (`adco_v1_2_1` vs. `bm25_flat`):**
   - **Binary Resolve Rate (non-inferiority / exploratory):** `0/80` vs. `0/80` (`Δ = 0.0 pp`, McNemar `p = 1.0`).
   - **Continuous 1-Hop Dependency Completeness (`tier2_complete_ratio`, Paired Wilcoxon Signed-Rank + Cliff's $\delta$):**
     - **`B = 1000`:** `adco_v1_2_1` (`1.0000`) vs. `bm25_flat` (`0.0893`) -> Wilcoxon **`p = 1.251e-15`**, Cliff's $\delta = +0.9500$ (large effect).
     - **`B = 4000`:** `adco_v1_2_1` (`1.0000`) vs. `bm25_flat` (`0.2269`) -> Wilcoxon **`p = 2.324e-14`**, Cliff's $\delta = +0.9625$ (large effect).
     - vs. `adco_v1_1`: `B = 1000` (`1.0000` vs. `0.7485`, `p = 1.907e-06`, $\delta = +0.3625$); `B = 4000` (`1.0000` vs. `0.9354`, `p = 5.835e-05`, $\delta = +0.2625$).

---

## 3. Pre-Registered Falsification Criteria Audit (`research/37` §6)

| # | Falsification Criterion | Observed Result | Verdict |
|---|---|---|---|
| 1 | `adco_v1_2_1` strict `Tok(Render) <= B` compliance `< 100%` | `160 / 160` (`100.0%`, `0` violations) | **NOT FALSIFIED (PASS)** |
| 2 | Any `solver_regime == "strict"` instance has `tier2_complete_ratio < 1.00` | `0` violations (`1.0000` across all `160` cells) | **NOT FALSIFIED (PASS)** |
| 3 | Primary Endpoint P1 (`adco_v1_2_1` vs `adco_v1_1` resolve rate) fails Holm-adjusted `p < 0.05` | `0/80` vs `0/80`, Holm `p = 1.0` *(complete 7B floor effect)* | **TRIGGERED / FALSIFIED UNDER 7B LOCAL MODEL** |
| 4 | `adco_v1_2_1` regresses on `FEATURE` resolve rate relative to `adco_v1_1` | `0/5` vs `0/5` (`Δ = 0.0 pp`) | **NOT FALSIFIED (PASS)** |
| 5 | At `B = 4000`, `adco_v1_2_1` fails non-inferiority vs `bm25_flat` (within `-3 pp`) while improving `tier2_complete_ratio` | `Δ = 0.0 pp` and `tier2_complete_ratio` `1.0000` vs `0.2269` (`p = 2.324e-14`) | **NOT FALSIFIED (PASS)** |
