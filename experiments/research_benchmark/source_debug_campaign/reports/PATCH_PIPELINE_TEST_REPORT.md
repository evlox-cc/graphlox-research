# GraphLox — Patch Pipeline Test & Replay Report (`SD-02`)

**Date**: 2026-12-28 | **Raw Data**: `benchmarks/p3_pipeline_replay_20.json`  
**Implementation**: `src/graphlox/product/v29_debug/patch_pipeline.py` | **Unit Tests**: `tests/unit/product/test_v29_debug.py`

---

## 1. Unit & Edge-Case Verification Matrix (All Passed)

| Difficult Test Case | Test Function | Expected Behavior | Verified Result |
|---|---|---|---|
| Delimiter variant (`<<<END` before `===` & at close, observed in `matplotlib-14623`) | `test_sd02_delimiter_variants_and_truncation_repetition_detection` | Extract cleanly & compile exact diff | **PASS** (`matched_exact`, valid diff) |
| Degenerate repetition loop (observed in `matplotlib-25479`) | `test_sd02_delimiter_variants_and_truncation_repetition_detection` | Flag `detect_repetition_or_truncation() == True` | **PASS** |
| Truncated unclosed markdown diff fence | `test_sd02_delimiter_variants_and_truncation_repetition_detection` | Flag truncation + `suspected_truncation=True` | **PASS** |
| Incorrect uniform indentation (4-space dedented class method) | `test_sd02_difficult_patch_cases_and_real_git_apply` | Preserve exact 4-space indent (`matched_uniform_indent`, `shift=4`) | **PASS** (verified by real `git apply`) |
| Duplicate / ambiguous anchor (matches 2 locations) | `test_sd02_difficult_patch_cases_and_real_git_apply` | Strict reject (`ok=False`, `"Ambiguous"`) | **PASS** (zero silent edits) |
| Missing anchor | `test_sd02_difficult_patch_cases_and_real_git_apply` | Strict reject (`ok=False`, `"not found"`) | **PASS** |
| Partial multi-edit failure (Edit #1 valid, Edit #2 invalid) | `test_sd02_difficult_patch_cases_and_real_git_apply` | Atomic rollback (`ok=False`, `unified_diff=None`, `partial_failure_rolled_back=True`) | **PASS** |
| Multi-file modification (2 files simultaneously) | `test_sd02_difficult_patch_cases_and_real_git_apply` | Valid multi-file diff passing real `git apply --check` & `git apply` | **PASS** |
| Path traversal (`../outside.py`) & duplicate file headers | `test_sd02_difficult_patch_cases_and_real_git_apply` | Strict reject by `validate_unified_diff_v29()` | **PASS** |

---

## 2. Replay on All 20 Historical Real `P3` Model Outputs (`Dev 10 + Val 5 + Held-Out 5`)

| Metric | `v28-CR` Patch Pipeline | **`v29_debug` Patch Pipeline (`SD-02`)** | Delta / Diagnostics |
|---|---:|---:|---|
| Total historical `P3` responses replayed | 20 | 20 | Identical raw model outputs |
| Cleanly compiled & `git apply` succeeded | 7 / 20 (35%) | **8 / 20 (40%)** | **+1 rescued (`matplotlib__matplotlib-14623` `<<<END` variant!)** |
| Degenerate repetition / truncation flagged | 0 (unclassified) | **2 / 2 flagged** | `mwaskom__seaborn-3187` (truncated), `matplotlib__matplotlib-25479` (repetition loop) |
| Partial multi-edit failures atomically rolled back | 0 (untracked) | **2 / 2 rolled back cleanly** | `django__django-14631`, `matplotlib__matplotlib-25775` (zero damaged files) |
