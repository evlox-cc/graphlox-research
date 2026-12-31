# Baseline Comparison: Historical Qwen 7B (`v3.1`) vs Hosted Claude Sonnet 5.6

**Baseline Source (Not Re-Run):** Historical frozen `v3.1` records (`experiments/research_benchmark/v31_model_context_campaign/`):
- **Dev Exact Pipeline Control:** Qwen2.5-Coder 7B (`Q4_K_M`) on **exact same `v3.1` Combined** (`v31_combined_dev5`).
- **Dev & Val Best Qwen 7B Execution Control:** Qwen2.5-Coder 7B (`Q4_K_M`) on `v3.0 + 8192` (`v30_ctx8192_dev5` and `v30_ctx8192_val5`, selected as Qwen's best Dev arm).

---

## 1. Exact Pipeline Control on Development (`N = 5`, Identical Frozen `v3.1` Combined)

| Metric | Qwen2.5-Coder 7B (`v31_combined_dev5`) | Claude Sonnet 5.6 (`claude-sonnet-5-6`) | Delta | Attribution |
|---|---:|---:|---:|---|
| Issue Analysis JSON Valid | 5 / 5 (100%) | 5 / 5 (100%) | 0 pp | Tied |
| Exploration Gold-File Recall | 100.0% | 100.0% | 0 pp | **GraphLox retrieval (unchanged)** |
| Plan Gold-File Recall | 90.0% | 90.0% | 0 pp | Tied |
| Multi-File Plan Complete (of 4) | 3 / 4 (75%) | 3 / 4 (75%) | 0 pp | Tied |
| **Valid Patches** | 1 / 5 (20%) | **5 / 5 (100%)** | **+80.0 pp** | **Model capability** |
| **Applied Patches** | 1 / 5 (20%) | **5 / 5 (100%)** | **+80.0 pp** | **Model capability** |
| **Mean Patch Gold-File Coverage** | 0.20 | **1.00** | **+0.80** | **Model capability** |
| **Multi-File Patch Complete (of 4)** | 1 / 4 (25%) | **4 / 4 (100%)** | **+75.0 pp** | **Model + `v3.1` completeness check** |
| **Existing Base Tests Passed** | 1 / 5 (20%) | **3 / 5 (60%)** | **+40.0 pp** | **Model capability** |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **3 / 5 (60%)** | **+60.0 pp** | **Model + GraphLox `v3.1` context** |
| Mean Prompt Tokens / Task | 9,702 | 14,877 | +53.3% | Longer revision context + Claude tokenizer |
| Mean Completion Tokens / Task | 2,430 | 7,422 *(incl. thinking)* | +205.4% | Adaptive thinking tokens |
| Mean Wall Latency / Task | 595.4 s | **97.7 s** | **-83.6% (6.1× faster)** | Hosted API vs local CPU-only |
| Total Split Cost (USD) | \$0.00 | **\$0.5199** *(clean)* | +\$0.52 | Anthropic API |

---

## 2. Combined 10-Task Comparison (5 Dev + 5 Val: Best Qwen 7B vs Claude Sonnet 5.6)

| Metric | Qwen 7B Best Execution (`v3.0 + 8192`, `N = 10`) | Claude Sonnet 5.6 (`v3.1` Combined, `N = 10`) | Delta |
|---|---:|---:|---:|
| Exploration Gold-File Recall | 60.0% (`70%` Dev / `50%` Val) | **75.0%** (`100%` Dev / `50%` Val) | +15.0 pp *(from `v3.1` anti-dilution on Dev, NOT Claude!)* |
| Plan Gold-File Recall | 50.0% (`60%` Dev / `40%` Val) | **80.0%** (`90%` Dev / `70%` Val) | +30.0 pp *(GraphLox `v3.1` + Claude repo knowledge on Val)* |
| **Valid & Applied Patches** | 7 / 10 (70%) | **10 / 10 (100%)** | **+30.0 pp** |
| **Mean Patch Gold-File Coverage** | 0.40 | **0.85** | **+0.45** |
| **Multi-File Patch Complete (of 8)** | 0 / 8 (0%) | **5 / 8 (62.5%)** | **+62.5 pp** |
| **Existing Base Tests Passed** | 2 / 10 (20%) | **5 / 10 (50%)** | **+30.0 pp** |
| **Official `fail_to_pass` Resolved** | **0 / 10 (0%)** | **4 / 10 (40%)** | **+40.0 pp** |
| Mean Wall Latency / Task | 422.3 s | **92.3 s (4.6× faster)** | -330.0 s |
| Clean 10-Task API Cost | \$0.00 | **\$0.9852** | +\$0.99 |

---

## 3. Exact Behavioral Shift Between Qwen 7B and Claude Sonnet 5.6

- **Eliminated 100% of 7B mechanical collapse:** Zero `SEARCH == REPLACE` no-ops (vs 5/10 tasks on Qwen), zero syntax regressions during revision (vs 3/10 on Qwen), zero line-number echoing, and zero truncation failures on implementation attempts.
- **Activated GraphLox `v3.1`'s closed-loop revision:** On `matplotlib__matplotlib-24870` (Dev) and `pydata__xarray-3095` (Val), GraphLox's `MultiFilePlanner` completeness check caught an incomplete Attempt 0 patch and triggered a bounded revision that led directly to **official SWE-bench resolution**. Qwen 7B could not exploit the exact same revision feedback.
- **Exposed remaining GraphLox weaknesses:** Now that model collapse is gone, remaining failures cleanly expose **GraphLox retrieval gaps on unseen tasks (`50%` Val recall)** and **evaluation harness bugs** (`test_patch` collision + whole-suite exit-code checks).
