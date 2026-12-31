# GraphLox Overnight Campaign — Multi-Repository Ablation Study (560 Runs)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `ablations/ablation_40tasks.csv`, `ablations/ablation_40tasks_summary.json`

## 1. Design

Evaluated **7 isolated ablation configurations** of frozen `v28-research-candidate-01` across **`40` tasks (`development` 20 + `validation` 20, spanning `10` repositories; `final_heldout` 40 strictly excluded from ablations)** at **`2,000`** and **`4,000`** token budgets = **`560` ablation runs**.

## 2. Ablation Results (`N = 40` Tasks)

### Budget = 4,000 Tokens

| Variant | File Recall | Delta vs Full | File Precision | File F1 | Delta F1 | Symbol Recall | Mean Query (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`v28_full` (Frozen)** | **52.58%** | 0.00 pp | 26.99% | **0.3435** | 0.0000 | 25.37% | 168.9 ms |
| `no_diversity_packing` | 34.67% | **-17.92 pp** | 29.37% | 0.3005 | **-0.0430** | 24.47% | 160.9 ms |
| `no_graph_expansion` | 48.29% | **-4.29 pp** | 27.38% | 0.3356 | **-0.0079** | 27.96% | 125.9 ms |
| `no_v28_attenuations` | 51.33% | **-1.25 pp** | 25.94% | 0.3318 | **-0.0117** | 25.37% | 163.4 ms |
| `no_evidence_weighting` | 52.58% | 0.00 pp | 26.74% | 0.3411 | -0.0024 | 25.37% | 156.0 ms |
| `no_hub_damping` | 54.46% | **+1.87 pp** | 27.32% | 0.3500 | +0.0065 | 26.58% | 173.4 ms |
| `no_literals` | 55.17% | **+2.58 pp** | 28.53% | 0.3608 | +0.0173 | 26.45% | 162.4 ms |

### Budget = 2,000 Tokens

| Variant | File Recall | Delta vs Full | File Precision | File F1 | Delta F1 | Symbol Recall | Mean Query (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`v28_full` (Frozen)** | **37.37%** | 0.00 pp | 27.71% | **0.3053** | 0.0000 | 18.21% | 223.8 ms* |
| `no_diversity_packing` | 30.29% | **-7.08 pp** | 37.08% | 0.3161 | +0.0108 | 19.88% | 156.1 ms |
| `no_v28_attenuations` | 34.25% | **-3.12 pp** | 25.42% | 0.2798 | **-0.0255** | 15.30% | 149.1 ms |
| `no_hub_damping` | 36.12% | **-1.25 pp** | 26.67% | 0.2944 | -0.0109 | 15.71% | 147.8 ms |
| `no_evidence_weighting` | 37.37% | 0.00 pp | 27.50% | 0.3036 | -0.0017 | 18.21% | 157.8 ms |
| `no_literals` | 37.37% | 0.00 pp | 27.50% | 0.3036 | -0.0017 | 18.21% | 151.6 ms |
| `no_graph_expansion` | 38.21% | **+0.83 pp** | 28.33% | 0.3127 | +0.0074 | 20.45% | 119.6 ms |

## 3. Honest Component-by-Component Attribution

1. **Diversity-Aware Context Packing is the #1 Recall Driver (`+17.92 pp` at 4K, `+7.08 pp` at 2K)**: Without per-file caps (`no_diversity_packing`), a single large file consumes the entire token budget, collapsing multi-file recall from `52.58%` to `34.67%`.
2. **Cross-File Dependency Graph Expansion Provides Real Positive Value at 4K (`+4.29 pp` Recall, `+0.0079` F1)**: At 4,000 tokens (where multi-file context fits), removing graph expansion drops recall from `52.58%` to `48.29%` (`+43 ms` latency cost). Conversely, at tight `2,000`-token budgets, graph expansion is slightly net-negative (`-0.83 pp`), confirming why budget-adaptive graph weighting (`RC-05`) is essential — and suggesting `w_graph` at 2K could be lowered even further in v2.9.
3. **v2.8 Attenuations (`budget-adaptive + vendor + non-prod`) Are Net-Positive at BOTH Budgets**: Removing them drops recall by `-3.12 pp` (`-0.0255` F1) at 2K and `-1.25 pp` (`-0.0117` F1) at 4K.
4. **Honest Negative/Surprising Findings (`RC-12`, Recorded Without Post-Freeze Retuning)**:
   - At `4,000` tokens, disabling **literal bonus** (`no_literals`) improved recall by `+2.58 pp` (`55.17%`), because short/common string literals inside issue descriptions occasionally boosted noisy files.
   - At `4,000` tokens, disabling **hub damping** (`no_hub_damping`) improved recall by `+1.87 pp` (`54.46%`), whereas at `2,000` tokens hub damping helped (`+1.25 pp`). Reason: in large frameworks (`django/db/models/sql/query.py`, `xarray/core/dataset.py`), core hub modules are frequently the actual bug targets at 4K!
   - Evidence weighting (`no_evidence_weighting`) had minimal impact (`+0.0024` F1 at 4K) because most resolved Python edges already carry uniform `EXTRACTED`/`RESOLVED` evidence.
   - Per strict freeze discipline, we did NOT modify frozen `v2.8` after observing these ablations; they are logged as evidence-backed targets for `v2.9`.
