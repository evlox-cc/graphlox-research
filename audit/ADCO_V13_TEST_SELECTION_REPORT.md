# ADCO v1.3 — RQ-B: Task-Aware Test-File Selection Report

**Dataset**: Frozen Django benchmark (`15 tasks × 2 budgets = 30 runs`; all 15 tasks are `EXPLAIN`/`BUG_FIX`/`FEATURE`, none are `TaskKind.TEST`)

## Measured Results

| Variant | Total Tok | Mean Tok | Red vs V0 | 95% CI | Util % | Edge % | Test % | File R / P / F1 | Sym R / P / F1 | Warm Lat (Med/p95) |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| `TEST_A_DEFAULT` | 72,525 | 2417.5 | **+0.00%** | [+0.0%, +0.0%] | 96.6% | 23.9% | 23.9% | 81.7% / 18.9% / **29.1%** | 55.7% / 22.4% / **26.2%** | 1.47s (1.42s / 1.85s) |
| `TEST_B_INTENT` | 72,387 | 2412.9 | **+0.19%** | [-0.1%, +0.5%] | 96.4% | 26.0% | 0.0% | 81.7% / 27.7% / **37.1%** | 60.9% / 27.6% / **30.9%** | 1.38s (1.31s / 1.80s) |
| `TEST_C_RELEVANCE` | 72,555 | 2418.5 | **-0.04%** | [-0.3%, +0.4%] | 96.5% | 24.7% | 16.9% | 81.7% / 23.7% / **32.5%** | 59.6% / 24.6% / **29.1%** | 1.40s (1.33s / 1.81s) |
| `TEST_D_CONDITIONAL` | 72,551 | 2418.4 | **-0.04%** | [-0.3%, +0.2%] | 96.6% | 26.1% | 2.8% | 81.7% / 25.9% / **34.9%** | 60.4% / 27.3% / **30.5%** | 1.40s (1.34s / 1.81s) |

## Key Findings
- **`TEST_B_INTENT` (`V2`)** reduced irrelevant test-file tokens from **`23.9% -> 0.0%`** on non-test tasks while boosting **File F1 by `+8.0 pp` (`29.1% -> 37.1%`)**, **Symbol Recall by `+5.2 pp` (`55.7% -> 60.9%`)**, and **Symbol F1 by `+4.7 pp` (`26.2% -> 30.9%`)**.
- **`TEST_D_CONDITIONAL`** offers a strong conservative alternative (`test=2.8%`, `sR=60.4%`, `sF1=30.5%`, `fF1=34.9%`) that preserves directly-linked `TESTS` examples.
- Unit test verification (`test_test_selection_excludes_unrelated_tests_but_retains_for_test_tasks`) confirms `TaskKind.TEST` and explicit test prompts retain full test context.
- **Recommendation**: **Accept `TASK_INTENT_FILTER`** (with `CONDITIONAL_UTILITY` retained as a secondary experimental arm for live bug-reproduction evaluation).
