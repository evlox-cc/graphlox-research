# GraphLox — Patch Generation Pipeline Diagnosis

**Date**: 2026-12-28 | **Implementation**: `src/graphlox/product/v28_coding_reliability/patch_pipeline.py`

---

## 1. End-to-End Trace of the Patch Pipeline

```text
Raw Model Response
  -> Response Boundary Detection & Extraction (30/30 clean in baseline; 12/12 clean in Dev4 study)
  -> Format Compilation (P3 SEARCH/REPLACE -> difflib.unified_diff) OR Raw Diff Extraction (P1/P2)
  -> Strict Deterministic Validation (`validate_unified_diff_strict`: headers, path confinement, duplicate files, hunk arithmetic)
  -> Isolated Disposable Git Worktree Application (`git apply --check` + `git apply` + `git status --porcelain`)
  -> Official SWE-bench Docker Container (`git apply model.patch && git apply official_test.patch && test_cmd`)
```

---

## 2. Where Failures Actually Originated (Quantified)

### A. In the Original Frozen v2.8 Pipeline (`ollama_dev_10`, `30` runs)
1. **Extraction (`RC-CODE-06`)**: `0 / 30` failures (`100%` clean extraction; `0 / 30` copied `123 | ` line-number prefixes).
2. **Hunk Arithmetic (`RC-CODE-05`)**: `14 / 30` (`46.7%`) failed `@@ -old,count +new,count @@` header counting.
3. **`git apply` Context Alignment (`RC-CODE-07`)**: `14 / 30` (`46.7%`) passed validation yet failed `git apply --check`.
4. **Counterfactual Isolation Proof**: Recomputing ONLY hunk-header arithmetic offline on all `14` invalid diffs made **only `1 / 14`** (`sphinx-doc__sphinx-10673` v2.8) apply cleanly! The other `13 / 14` STILL failed `git apply` because **missing target lines (`8.6%` gold-symbol line coverage)** caused the model to hallucinate context lines and line offsets!

### B. After Context Remediation (`v28-coding-reliability-candidate-01`, `prompt_study_dev4`)
1. Raising exact gold-symbol source-line coverage (`8.6% -> 15.1%` at 2K; `sklearn-10297`: `18% -> 46%`, `xarray-3993`: `20% -> 32%`) immediately lifted **`P1_baseline_raw_diff` clean patch application from `0 / 4` (frozen v2.8) to `2 / 4` (`50%`)** on the exact same 4 tasks and exact same 7B model!
2. For `P3_verbatim_search_replace`, eliminating manual hunk counting via `difflib.unified_diff` exposed a single deterministic formatting quirk of `qwen2.5-coder:7b`: **uniform block dedenting** of class methods (stripping 4 leading spaces from `def __init__`). Adding strict unique uniform-indent matching resolved that failure cleanly and turned `scikit-learn__scikit-learn-10297` into an **official `29/29` SWE-bench pass (`RESOLVED_F2P = True`)**!
3. Remaining `P3` compile failures on `django-16256`, `xarray-3993`, and `sphinx-10673` were **genuine verbatim paraphrasing by 7B** (the model invented lines in `<<<SEARCH` that did not exist in the file — e.g., searching for `async def acreate` which did not yet exist in `related_descriptors.py`, or altering `Dataset.integrate`'s signature!). Our strict compiler correctly rejected these rather than silently corrupting files.
