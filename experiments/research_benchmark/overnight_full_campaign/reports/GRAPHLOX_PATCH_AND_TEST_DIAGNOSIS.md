# GraphLox Overnight Campaign — Patch Extraction, Validation, Application & Test Diagnosis

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Artifacts**: `patches/ollama_dev_10/*.patch`, `tests/ollama_dev_10/*.json`, `model_evaluation/ollama_dev_10/*.json`

## 1. End-to-End Patch Pipeline Funnel (`30` Runs)

| Stage | BM25 (`n=10`) | v2.7 (`n=10`) | v2.8 (`n=10`) | Total (`n=30`) | % of Total |
|---|---:|---:|---:|---:|---:|
| Model response succeeded | 10 | 10 | 10 | 30 | 100.0% |
| Unified diff extracted (`extract_unified_diff`) | 10 | 10 | 10 | 30 | 100.0% |
| Structurally valid diff (`validate_unified_diff`) | 7 | 5 | 4 | **16** | 53.3% |
| Applied cleanly in isolated worktree (`git apply`) | 1 | 1 | 0 | **2** | 6.7% |
| Executed in official SWE-bench Docker + `test_patch` | 1 | 1 | 0 | **2** | 6.7% |
| **Passed official `fail_to_pass` tests (`resolved_official_f2p`)** | **0** | **0** | **0** | **0** | **0.0%** |

## 2. Failure Mode Breakdown (`30 / 30` Non-Resolved Runs)

### Failure Category 1 — Unified-Diff Hunk Arithmetic Mismatch (`14 / 30` = `46.7%`)
All `14` validation failures were caused by `qwen2.5-coder:7b` miscounting added/removed/context lines inside `@@ -old,count +new,count @@` headers — even when given 100% verbatim contiguous `SOURCE (lines S-E):` blocks! Representative logged errors:
- `scikit-learn__scikit-learn-10297` (`BM25`, rec=1.00): `Hunk #3 count mismatch: header (-6,+7) vs body (-5,+6)`
- `scikit-learn__scikit-learn-10297` (`v2.7`, rec=1.00): `Hunk #4 count mismatch: header (-6,+7) vs body (-5,+6)`
- `scikit-learn__scikit-learn-10297` (`v2.8`, rec=1.00): `Hunk #2 count mismatch: header (-6,+7) vs body (-6,+9)`
- `sphinx-doc__sphinx-10673` (`v2.7`, rec=0.33): `Hunk #1 count mismatch: header (-6,+10) vs body (-6,+7)`
- `sphinx-doc__sphinx-10673` (`v2.8`, rec=0.33): `Hunk #1 count mismatch: header (-6,+7) vs body (-4,+6)`

**Key Counter-Intuitive Finding (Explaining BM25 `7/10` vs v2.8 `4/10` Valid Diffs)**:
When BM25 retrieved `0%` gold files (`astropy`, `matplotlib`, `requests`, `pylint`), the 7B model hallucinated short single-hunk guesses (`~150–200` tokens), which are trivially easier to count hunks for (though guaranteed to fail `git apply` or tests!). When `v2.8` retrieved the real 80-line target files (`100%` recall on `matplotlib-24870`, `xarray-3993`, `sklearn-10297`), the 7B model attempted larger multi-hunk edits (`214–467` tokens) and made off-by-1/off-by-2 hunk-header arithmetic mistakes.

### Failure Category 2 — `git apply` Context / Line-Offset Rejection (`14 / 30` = `46.7%`)
Of the `16` structurally valid diffs, `14` failed `git apply` in an isolated git worktree because the 7B model:
1. Emitted hallucinated or paraphrased context lines / wrong file paths (especially when `file_recall == 0%`), or
2. Shifted line numbers or omitted blank/indentation lines within multi-line Python blocks (`xarray-3993` `v2.8` had `100%` gold-file recall yet still missed exact context whitespace).

### Failure Category 3 — Official SWE-bench `fail_to_pass` Test Failure (`2 / 30` = `6.7%`)
Two patches passed extraction, hunk validation, AND `git apply`, and were tested inside their official SWE-bench Docker containers with their official held-out `test_patch` applied:
1. `astropy__astropy-13398` (`A_bm25_baseline`, `rec = 0%`): Applied a patch to a non-gold file; official `test_patch` failed with non-zero exit code.
2. `pytest-dev__pytest-8399` (`C_graphlox_v27`, `rec = 50%`): Applied cleanly to one relevant file, executed `pytest` with official `test_patch` inside Docker, and failed the official `fail_to_pass` regression check (`exit_code != 0`).

## 3. Infrastructure & Harness Validation

- **Zero environment failures (`0/30`)**, **zero extraction failures (`0/30`)**, **zero Ollama timeouts (`0/30`)** — confirming our verified `/api/ps` warmup (`keep_alive="30m"`) and official SWE-bench `test_patch` Docker runner eliminated all infrastructure confounders!
- **Engineering Implication**: Raw unified-diff output is fundamentally hostile to quantized `7B` local models. Replacing raw unified diffs with a structured **Search-and-Replace (`OLD_BLOCK` / `NEW_BLOCK`)** edit interface (for product usage; keeping frozen Spec 37 untouched!) plus running funded frontier models (`Claude Sonnet`, `DeepSeek V3.2`) is the required path to measuring real downstream SWE-bench resolution lift.
