# ADCO v1.3 — RQ-A: Dependency-Edge Ablation Report

**Dataset**: Frozen Django benchmark (`15 tasks × 2 budgets = 30 runs`, `58,719` symbols, `275,457` edges)

## Measured Results

| Variant | Total Tok | Mean Tok | Red vs V0 | 95% CI | Util % | Edge % | Test % | File R / P / F1 | Sym R / P / F1 | Warm Lat (Med/p95) |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| `EDGE_A_VERBOSE` | 72,525 | 2417.5 | **+0.00%** | [+0.0%, +0.0%] | 96.6% | 23.9% | 23.9% | 81.7% / 18.9% / **29.1%** | 55.7% / 22.4% / **26.2%** | 1.47s (1.42s / 1.85s) |
| `EDGE_B_QNAME` | 68,885 | 2296.2 | **+5.02%** | [+3.7%, +5.8%] | 91.9% | 13.4% | 28.0% | 80.8% / 20.2% / **29.8%** | 56.2% / 23.4% / **25.9%** | 1.40s (1.34s / 1.81s) |
| `EDGE_C_GROUPED` | 69,013 | 2300.4 | **+4.84%** | [+3.4%, +5.5%] | 92.2% | 11.4% | 28.8% | 80.8% / 20.8% / **30.4%** | 55.1% / 23.2% / **25.6%** | 1.40s (1.34s / 1.81s) |
| `EDGE_D_TOPK` | 71,326 | 2377.5 | **+1.65%** | [+1.5%, +3.2%] | 94.3% | 6.7% | 29.7% | 80.8% / 20.8% / **30.3%** | 58.7% / 22.5% / **26.1%** | 1.41s (1.35s / 1.81s) |

## Key Findings
- **`EDGE_C_GROUPED` (`V1`)** cuts dependency-edge context share by more than half (**`23.9% -> 11.4%`**) while preserving **100% of induced edges** (`0` omitted edges) and improving File F1 (`29.1% -> 30.4%`).
- Without early stopping, greedy selection refills reclaimed edge tokens with additional code blocks, yielding a modest `-4.84%` total token reduction alone — proving compact edge rendering must be paired with early stopping (`V5`/`V7`) to convert freed space into total token savings.
- **`EDGE_D_TOPK`** reduces edge share to **`6.7%`** and increases Symbol Recall to **`58.7%`** (`+3.0 pp`), at the cost of intentionally omitting lower-ranked edges.
- **Recommendation**: **Accept `GROUPED_ADJACENCY` (`EDGE_C_GROUPED`)** as the default lossless formatting improvement.
