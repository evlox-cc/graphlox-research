# GraphLox Overnight Campaign — Formal Statistical Analysis (`N = 80`)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Output**: `statistics/statistical_analysis.json` | **Script**: `statistics/run_stats.py`

## 1. Statistical Methodology

- **Test Family**: Two-sided paired **Wilcoxon signed-rank test** (`scipy.stats.wilcoxon`, `zero_method="wilcox"`) on per-task paired score differences (`System B − System A`).
- **Confidence Intervals**: Non-parametric **95% percentile bootstrap CIs** (`B = 5,000` resamples, deterministic `seed = 42`).
- **Effect Sizes**: Paired **Cohen's `d_z`** (`mean(diff) / sd(diff)`) and **rank-biserial correlation `r`**.
- **Multiple Comparison Correction**: **Holm-Bonferroni** family-wise error correction across all primary retrieval endpoint comparisons within each evaluation family (`alpha = 0.05`).

## 2. Primary Paired Comparisons — Overall (`N = 80` Tasks, `12` Repositories)

### A. Frozen GraphLox v2.8 vs Conventional BM25 Baseline (`N = 80`)

| Budget | Metric | Mean BM25 | Mean v2.8 | Paired Diff (`v2.8 − BM25`) | 95% Bootstrap CI | Wins / Ties / Losses | Cohen's `d_z` | `p_holm` | Significant (`<0.05`)? |
|---:|---|---:|---:|---:|---|---|---:|---:|---|
| **1,000** | File Recall | 13.2% | **36.1%** | **+22.89 pp** | [+16.17, +29.85] pp | **39 / 38 / 3** | 0.72 | **1.74e-05** | **YES** |
| **1,000** | File F1 | 0.159 | **0.354** | **+0.1948** | — | — | — | **1.59e-04** | **YES** |
| **1,000** | Symbol Recall | 6.8% | **18.9%** | **+12.01 pp** | — | — | — | **3.61e-03** | **YES** |
| **2,000** | File Recall | 22.7% | **40.0%** | **+17.31 pp** | [+9.27, +25.24] pp | **31 / 44 / 5** | 0.48 | **5.97e-03** | **YES** |
| **2,000** | File F1 | 0.203 | **0.321** | **+0.1184** | — | — | — | **1.06e-02** | **YES** |
| **2,000** | Symbol Recall | 12.3% | **21.5%** | **+9.28 pp** | — | — | — | **1.83e-02** | **YES** |
| **4,000** | File Recall | 33.5% | **54.5%** | **+20.96 pp** | [+11.54, +30.27] pp | **37 / 35 / 8** | 0.49 | **2.91e-03** | **YES** |
| **4,000** | File F1 | 0.230 | **0.353** | **+0.1239** | — | — | — | **3.45e-03** | **YES** |
| **4,000** | Symbol Recall | 21.8% | **34.1%** | +12.29 pp | — | — | — | 8.73e-02 | Borderline (NS after Holm) |
| **8,000** | File Recall | 48.5% | **59.5%** | +11.00 pp | [+3.60, +18.50] pp | **26 / 46 / 8** | 0.32 | 1.73e-01 | NS after Holm |
| **8,000** | File F1 | 0.217 | **0.333** | **+0.1164** | — | — | — | **1.54e-04** | **YES** |
| **8,000** | Symbol Recall | 29.6% | **47.0%** | **+17.34 pp** | — | — | — | **8.44e-03** | **YES** |

### B. Frozen GraphLox v2.8 vs Unmodified GraphLox v2.6 (`N = 80`)

| Budget | File Recall Diff | 95% Bootstrap CI | W / T / L | `p_holm` (Recall) | File F1 Diff (`p_holm`) | Symbol Recall Diff (`p_holm`) |
|---:|---:|---|---|---:|---|---|
| **1,000** | **+24.12 pp** | [+15.42, +33.27] pp | **39 / 35 / 6** | **3.84e-04** | **+0.2369 (`1.97e-04`)** | **+12.45 pp (`1.12e-02`)** |
| **2,000** | **+25.16 pp** | [+15.95, +34.69] pp | **39 / 34 / 7** | **4.02e-04** | **+0.2166 (`2.11e-05`)** | **+13.84 pp (`7.24e-03`)** |
| **4,000** | **+30.62 pp** | [+20.00, +40.62] pp | **43 / 32 / 5** | **1.46e-04** | **+0.2425 (`<1e-08`)** | **+18.61 pp (`2.46e-03`)** |
| **8,000** | **+26.77 pp** | [+16.46, +37.08] pp | **35 / 38 / 7** | **4.86e-04** | **+0.2282 (`<1e-08`)** | **+25.18 pp (`1.06e-04`)** |

### C. Frozen GraphLox v2.8 vs Unmodified GraphLox v2.7 (`N = 80`) — Honest Significance Assessment

| Budget | File Recall Diff | 95% Bootstrap CI | W / T / L | `p_holm` (Recall) | File F1 Diff (`p_holm`) | Interpretation |
|---:|---:|---|---|---:|---|---|
| **1,000** | **+6.98 pp** | **[+2.81, +11.67] pp** | **13 / 65 / 2** | 0.0778 | +0.0675 (`0.0741`) | Directional improvement (`95% CI > 0`, 13W vs 2L); marginally above `0.05` after strict 60-test Holm penalty |
| **2,000** | +3.54 pp | [-1.25, +8.96] pp | 9 / 66 / 5 | 1.0000 | +0.0249 (`1.0000`) | Positive point estimate, not statistically significant |
| **4,000** | +3.38 pp | [-1.16, +8.11] pp | 10 / 65 / 5 | 1.0000 | +0.0228 (`1.0000`) | Positive point estimate (`2:1` win/loss ratio), not statistically significant |
| **8,000** | +4.37 pp | [0.00, +9.17] pp | **10 / 67 / 3** | 1.0000 | +0.0247 (`1.0000`) | Positive point estimate (`10W vs 3L`), not statistically significant |

*Important Statistical Honesty*: While `v2.8` achieves **massive, highly statistically significant gains over both BM25 (`p_holm` down to `1.74e-05`) and v2.6 (`p_holm < 5e-04` everywhere)**, the incremental retrieval gain of `v2.8` over `v2.7` (`+3.4 pp` to `+7.0 pp` recall, `13W/2L` at 1K) is **consistently positive but does NOT reach Holm-corrected `p < 0.05`** across the 60-test family because both systems share the same BM25F lexical core (`65–67` ties out of `80` tasks). Meanwhile, `v2.8`'s warm latency speedup over `v2.7` (`163 ms` vs `261 ms`, `69.4 ms` vs `126.2 ms` on Django) and clean verbatim `SOURCE:` formatting are deterministic engineering improvements.

## 3. Locked Final Held-Out Split (`N = 40`) — `v2.8 vs BM25`

| Budget | Recall Diff | 95% Bootstrap CI | Cohen's `d_z` | `p_holm` (Recall) | F1 Diff | `p_holm` (F1) |
|---:|---:|---|---:|---:|---:|---:|
| **500** | **+17.62 pp** | [+9.40, +26.19] pp | 0.66 | **0.0178** | **+0.2248** | **0.0205** |
| **1,000** | **+26.28 pp** | [+16.67, +36.25] pp | **0.81** | **0.0065** | **+0.2327** | **0.0161** |
| **2,000** | +19.20 pp | [+7.83, +31.07] pp | 0.51 | 0.0843 | +0.1275 | 0.1450 |
| **4,000** | **+23.04 pp** | [+11.07, +35.12] pp | 0.59 | **0.0443** | **+0.1338** | **0.0439** |
| **8,000** | +13.45 pp | [+3.69, +23.75] pp | 0.41 | 0.4940 | **+0.1369** | **0.0131** |
