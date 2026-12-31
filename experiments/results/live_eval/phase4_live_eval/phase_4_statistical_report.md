# GraphLox Phase 4 Statistical Analysis Report

- **Protocol:** `research/37_phase_4_preregistered_experiment_protocol.md`
- **Manifest SHA-256:** `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` (`N = 80` tasks, split `HELD_OUT_PRIMARY_TEST`)
- **Records SHA-256:** `d3ee89d522bf143935afc8aba061709c218bf222ea21a97da07333ae6cadac63` (`640` raw records, `0` orphan, `0` invalid)
- **Bootstrap:** `10000` paired resamples, `seed = 42`

## 1. Arm Summary (Intent-to-Treat Over Full Manifest Denominator)

| Budget | Arm | Resolved / N | Resolve Rate | Agent Fail | Infra Fail | Budget OK | Mean Tier-2 Comp | Mean File F1 | Mean In Toks | Mean Billed USD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | `adco_v1_1` | 0 / 80 | 0.0000 | 72 | 8 | 1.0000 | 0.7485 | 0.2001 | 1606.3 | $0.000000 |
| 1000 | `adco_v1_2_1` | 0 / 80 | 0.0000 | 71 | 9 | 1.0000 | 1.0000 | 0.2328 | 1616.3 | $0.000000 |
| 1000 | `aider_repomap_style` | 0 / 80 | 0.0000 | 71 | 9 | 1.0000 | 1.0000 | 0.2546 | 1314.8 | $0.000000 |
| 1000 | `bm25_flat` | 0 / 80 | 0.0000 | 76 | 4 | 1.0000 | 0.0893 | 0.2653 | 1580.9 | $0.000000 |
| 4000 | `adco_v1_1` | 0 / 80 | 0.0000 | 59 | 21 | 1.0000 | 0.9354 | 0.1626 | 4798.6 | $0.000000 |
| 4000 | `adco_v1_2_1` | 0 / 80 | 0.0000 | 52 | 28 | 1.0000 | 1.0000 | 0.1956 | 4793.7 | $0.000000 |
| 4000 | `aider_repomap_style` | 0 / 80 | 0.0000 | 61 | 19 | 1.0000 | 1.0000 | 0.1783 | 4109.9 | $0.000000 |
| 4000 | `bm25_flat` | 0 / 80 | 0.0000 | 65 | 15 | 1.0000 | 0.2269 | 0.2234 | 4662.2 | $0.000000 |

## 2. Primary Pre-Registered Endpoints (2-Way Holm–Bonferroni)

| Endpoint | Budget | Comparison | Base Rate | Cand Rate | Risk Diff (95% CI) | Raw p | Holm p | Tier-2 Wilcoxon p | Cliff's δ |
|---|---:|---|---:|---:|---|---:|---:|---:|---:|
| `P1_B1000` | 1000 | `adco_v1_2_1` vs `adco_v1_1` | 0.0000 | 0.0000 | +0.0000 [+0.0000, +0.0000] | 1 | 1 | 1.907e-06 | +0.3625 |
| `P2_B1000` | 1000 | `adco_v1_2_1` vs `bm25_flat` | 0.0000 | 0.0000 | +0.0000 [+0.0000, +0.0000] | 1 | 1 | 1.251e-15 | +0.9500 |
| `P1_B4000` | 4000 | `adco_v1_2_1` vs `adco_v1_1` | 0.0000 | 0.0000 | +0.0000 [+0.0000, +0.0000] | 1 | 1 | 5.835e-05 | +0.2625 |
| `P2_B4000` | 4000 | `adco_v1_2_1` vs `bm25_flat` | 0.0000 | 0.0000 | +0.0000 [+0.0000, +0.0000] | 1 | 1 | 2.324e-14 | +0.9625 |

## 3. Preregistered Falsification Criteria (Spec 37 §6)

- **Any Gate Falsified:** `True` | **All 5 Gates Passed:** `False`
  - `gate1_budget_compliance_100pct`: **PASS**
  - `gate2_strict_regime_tier2_complete_100pct`: **PASS**
  - `gate3_p1_holm_significant_recovery`: **FAIL (FALSIFIED)**
  - `gate4_no_feature_category_regression`: **PASS**
  - `gate5_b4000_noninferior_vs_bm25_with_higher_tier2`: **PASS**
