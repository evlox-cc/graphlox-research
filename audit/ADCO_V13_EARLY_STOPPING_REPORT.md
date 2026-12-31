# ADCO v1.3 — RQ-C: Precision-Aware Early Stopping Report

**Dataset**: Frozen Django benchmark (`15 tasks × 2 budgets = 30 runs`)

## Measured Results

| Variant | Total Tok | Mean Tok | Red vs V0 | 95% CI | Util % | Edge % | Test % | File R / P / F1 | Sym R / P / F1 | Warm Lat (Med/p95) |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| `STOP_A_FILL` | 72,525 | 2417.5 | **+0.00%** | [+0.0%, +0.0%] | 96.6% | 23.9% | 23.9% | 81.7% / 18.9% / **29.1%** | 55.7% / 22.4% / **26.2%** | 1.47s (1.42s / 1.85s) |
| `STOP_B_MARGINAL` | 52,543 | 1751.4 | **+27.55%** | [+9.2%, +27.0%] | 79.0% | 23.5% | 23.1% | 81.7% / 23.4% / **32.3%** | 56.0% / 24.7% / **27.2%** | 1.39s (1.33s / 1.81s) |
| `STOP_C_COVERAGE` | 59,533 | 1984.4 | **+17.91%** | [+3.2%, +23.2%] | 83.8% | 25.0% | 21.5% | 77.2% / 28.3% / **31.9%** | 55.0% / 26.9% / **28.0%** | 1.39s (1.33s / 1.81s) |
| `STOP_D_COMBINED` | 27,473 | 915.8 | **+62.12%** | [+31.6%, +57.4%] | 53.5% | 22.7% | 19.6% | 77.2% / 33.2% / **38.5%** | 49.4% / 28.9% / **28.8%** | 1.37s (1.31s / 1.79s) |

## Key Findings
- **`STOP_B_MARGINAL`** achieved **`-27.55%`** context token reduction (`72,525 -> 52,543`, `79.0%` budget utilization) with **zero recall loss** (`File R = 81.7%` identical, `Sym R = 56.0%` higher than `55.7%` baseline) and higher F1 (`File F1 = 32.3%`, `Sym F1 = 27.2%`).
- **`STOP_D_COMBINED` (`V3`)** achieved **`-62.12%`** context token reduction (`72,525 -> 27,473`, `53.5%` utilization) and **`+9.4 pp` File F1 (`38.5%`)**, with a measured `-4.5 pp` File Recall (`77.2%`) and `-6.3 pp` Symbol Recall (`49.4%`) trade-off.
- **Recommendation**: **Accept precision-aware stopping**, evaluating both `STOP_B_MARGINAL` (zero-recall-loss conservative point) and `STOP_D_COMBINED` (aggressive efficiency point) in the live agent study.
