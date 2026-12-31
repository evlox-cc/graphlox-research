# ADCO v1.3 — Final Context Efficiency Research Report (Offline Phase Complete; Live Phase Pending Approval)

**Date**: 2026-12-25  
**Experiment Artifacts**: `experiments/adco_v13/`  
**Artifact SHA-256 Checksums**: `{
  "configs/ablation_configs.json": "64494e1e0c4ab76e6551cd1d9b2d27fb28b8c94e12a691ec265421b2889cfbca",
  "raw/all_runs.json": "23a3339b6005e4a8717f11e81500d4adf3250ee68f8d77ee6e0821c2964cd08c",
  "metrics/summary.json": "526975d4f86b76d5486aa46830514579fd3a0ee58bc7ac32dc266dcc83eaa2f8",
  "metrics/v0_to_v7_summary.csv": "0b8c198702ed6eb771bf938fd3161dff9fec267a84311f7fe3d414b53c474e7b"
}`

---

## 1. Research Motivation & Questions
ADCO v1.2.1 achieved `26.7×` faster retrieval (`1.51s` warm) and strong recall (`81.7%` file, `55.7%` symbol), but only `5.24%` matched-pair token reduction due to verbose edge text (`23.9%`), `tests/` contamination (`23.9%`), and budget-filling (`96.6%` util). ADCO v1.3 investigates RQ-A (compact edges), RQ-B (task-aware test selection), RQ-C (precision-aware stopping), RQ-D (cumulative agent token savings), and RQ-E (downstream task success).

## 2. Full `V0`–`V7` Offline Ablation Results (Django: `15 tasks × 2 budgets = 30 runs/variant`)

| Variant | Total Tok | Mean Tok | Red vs V0 | 95% CI | Util % | Edge % | Test % | File R / P / F1 | Sym R / P / F1 | Warm Lat (Med/p95) |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| `V0` | 72,525 | 2417.5 | **+0.00%** | [+0.0%, +0.0%] | 96.6% | 23.9% | 23.9% | 81.7% / 18.9% / **29.1%** | 55.7% / 22.4% / **26.2%** | 1.47s (1.42s / 1.85s) |
| `V1` | 69,013 | 2300.4 | **+4.84%** | [+3.4%, +5.5%] | 92.2% | 11.4% | 28.8% | 80.8% / 20.8% / **30.4%** | 55.1% / 23.2% / **25.6%** | 1.40s (1.34s / 1.81s) |
| `V2` | 72,387 | 2412.9 | **+0.19%** | [-0.1%, +0.5%] | 96.4% | 26.0% | 0.0% | 81.7% / 27.7% / **37.1%** | 60.9% / 27.6% / **30.9%** | 1.38s (1.31s / 1.80s) |
| `V3` | 27,473 | 915.8 | **+62.12%** | [+31.6%, +57.4%] | 53.5% | 22.7% | 19.6% | 77.2% / 33.2% / **38.5%** | 49.4% / 28.9% / **28.8%** | 1.37s (1.31s / 1.79s) |
| `V4` | 67,889 | 2263.0 | **+6.39%** | [+4.5%, +6.7%] | 91.2% | 11.0% | 0.0% | 81.7% / 24.8% / **35.7%** | 61.8% / 25.6% / **29.4%** | 1.38s (1.30s / 1.80s) |
| `V5` | 25,810 | 860.3 | **+64.41%** | [+35.5%, +60.6%] | 50.1% | 9.7% | 22.0% | 75.6% / 33.2% / **39.6%** | 51.1% / 27.6% / **28.2%** | 1.37s (1.31s / 1.79s) |
| `V6` | 22,254 | 741.8 | **+69.32%** | [+40.6%, +64.8%] | 45.6% | 22.4% | 0.0% | 77.2% / 46.0% / **49.3%** | 51.1% / 34.0% / **33.7%** | 1.36s (1.29s / 1.78s) |
| `V7` | 20,549 | 685.0 | **+71.67%** | [+45.7%, +68.7%] | 41.3% | 9.7% | 0.0% | 75.6% / 48.8% / **52.3%** | 52.1% / 32.7% / **32.7%** | 1.36s (1.29s / 1.79s) |

## 3. Performance & Cold-Start Accounting
- **Graph Loading (SQLite, amortized)**: `15.054 s`
- **Cold Index Build (first query only, amortized)**: `9.727 s`
- **Warm Intelligence Mean**: `1.338 s`
- **Warm End-to-End Retrieval (`V0` -> `V7`)**: `1.47 s -> 1.36 s` mean (`1.31 s` median, `2.18 s` p95) — ADCO v1.3 is **slightly faster** than v1.2.1 because early stopping terminates greedy selection sooner.
- **Peak RSS Memory**: `1143.3 MB`

## 4. Evidence-Based Conclusions & Next Gate (Step 13)
1. **Verified Offline Gains**:
   - **`V7` (Combined)** cuts generated context tokens by **`-71.67%`** (`72,525 -> 20,549`, `41.3%` budget utilization) while increasing **File F1 from `29.1% -> 52.3%` (`+23.2 pp`)** and **Symbol F1 from `26.2% -> 32.7%` (`+6.5 pp`)**, with a transparent `-6.1 pp` File Recall / `-3.6 pp` Symbol Recall trade-off (`75.6%` / `52.1%`).
   - **`V4` (Compact Edges + Task-Aware Tests)** achieves the **highest Symbol Recall (`61.8%`, `+6.1 pp` over v1.2.1)** while cutting edge share to `11.0%` and test noise to `0.0%`.
   - **`STOP_B_MARGINAL`** cuts tokens by **`-27.55%`** with **zero recall loss** (`81.7%` file / `56.0%` symbol).
2. **Unverified Pending Live Approval (RQ-D & RQ-E)**:
   - Cumulative multi-turn agent token savings and downstream task-success improvements have **not** been executed and are **not claimed**.
   - **Step 13 Gate**: Requesting explicit user approval to run the Oracle-Context Pilot (`OraclePilotSpec`) and multi-turn live benchmark using a capable model (`>= 35%` oracle pass rate) across Django, scikit-learn, and pytest.
