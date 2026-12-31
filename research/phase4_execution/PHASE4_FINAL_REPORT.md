# GraphLox Phase 4 — Final Research Report (`phase4_imac_qwen7b_640_p0_validated`)

> **Date:** `2026-12-23T15:07:00+0530`  
> **Experiment ID:** `phase4_imac_qwen7b_640_p0_validated`  
> **Host:** `iMac19,1` (Intel Core i9-9900K, 16 GB RAM, `x86_64`, macOS 15.8.4)  
> **Model:** `ollama / qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`, `$0.00` `local_ollama_zero_billing`)  
> **Matrix:** `4 core arms × 2 budgets {1000, 4000} × 80 held-out SWE-bench Verified tasks = 640 / 640` unique paired runs.

## Executive Summary

All **640 / 640** preregistered held-out cells completed under the frozen Phase 4 protocol with verified official SWE-bench Docker `test_patch` validation (P0-remediated). Under intent-to-treat analysis:
- **Binary Task Resolve Rate (`P1` / `P2`):** **`0 / 640` (`0.0%`)** across all four arms (`bm25_flat`, `aider_repomap_style`, `adco_v1_1`, `adco_v1_2_1`) at both `B = 1000` and `B = 4000`. Primary Endpoint `P1` (`adco_v1_2_1` vs `adco_v1_1`) therefore fails Holm-adjusted `p < 0.05` (`p = 1.0`), triggering Falsification Criterion #3 under this local 7B CPU-only model due to a complete model-capability floor (`76.3%` unified-diff `git apply` failure + `17.3%` CPU-only `180 s` timeouts).
- **Retrieval & Dependency Completeness (Fully Powered, `N = 80`):** `adco_v1_2_1` achieved **`100.0%`** strict token budget compliance (`160/160`), **`1.0000`** 1-hop mandatory dependency completeness (`p = 1.251e-15` vs `bm25_flat` at `B=1000`; `p = 2.324e-14` at `B=4000`), and the **highest gold-file retrieval hit rate** of all arms (`81.2%` at `B=4000`, `70.0%` at `B=1000`).
- **Key Methodological Contribution of This Execution:** Mid-run diagnosis caught and fixed a critical Docker validation defect (`SubprocessDockerRunner` omitting SWE-bench `test_patch`, conda `testbed` activation, and SymPy `bin/test`), preventing `6` false-positive `bm25_flat` passes from corrupting the final paper.

See [11_statistical_analysis_report.md](11_statistical_analysis_report.md), [12_independent_audit_report.md](12_independent_audit_report.md), and [../PHASE4_OVERNIGHT_EXECUTION_REPORT.md](../PHASE4_OVERNIGHT_EXECUTION_REPORT.md) for complete tables, hashes, and reproducibility details.
