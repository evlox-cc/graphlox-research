# GraphLox v2.3 — Phase 7 Token Budget Validation

**Date**: 2026-12-27  
**Measured Task**: `django__django-16256` (`TaskAwareRetrievalEngine`, exact `TiktokenTokenizer`).

| Requested Budget | Actual Tokens Used | Compliant (`used <= budget`) | Selected Files | File Prec | File Recall | Graceful Degradations | Omitted Candidates | Latency |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `500` | `341` | **PASS** | `1` | `0.0%` | `0.0%` | `1` | `69` | `7,567 ms` |
| `1,000` | `966` | **PASS** | `2` | `50.0%` | `50.0%` | `2` | `68` | `5,356 ms` |
| `2,000` | `1,968` | **PASS** | `4` | `25.0%` | `50.0%` | `0` | `66` | `5,259 ms` |
| `4,000` | `3,756` | **PASS** | `7` | `28.6%` | **`100.0%`** | `0` | `63` | `5,240 ms` |
| `8,000` | `7,913` | **PASS** | `11` | `18.2%` | **`100.0%`** | `1` | `56` | `5,141 ms` |
| `16,000` | `15,819` | **PASS** | `11` | `18.2%` | **`100.0%`** | `0` | `43` | `5,884 ms` |

**Verified**:
- **6 / 6 (`100%`) strict token-budget compliance** across `500`–`16,000` tokens.
- Zero duplicate overlapping spans; graceful `summary_only` fallback operates cleanly at tight budgets (`500`, `1,000`).
- `max_per_file=6` discovery cap + Pass 1 soft cap prevent giant classes from monopolizing context (verified by `test_diversity_pass_preserves_multi_file_coverage_and_budget`).
