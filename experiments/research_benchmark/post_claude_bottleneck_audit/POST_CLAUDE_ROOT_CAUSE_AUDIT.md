# GraphLox — Post-Claude Evaluation Bottleneck Root-Cause Audit

**Audit Directory:** `experiments/research_benchmark/post_claude_bottleneck_audit/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Execution Mode:** Strictly Offline Forensics + Isolated Versioned Corrections (`v3.2.0-bottleneck-rc1`) — **\$0.00 API spend, 0 model downloads, 40-task Held-Out set untouched, 41/41 protected checksums preserved.**

---

## 1. Executive Summary

Forensic re-verification of all 10 Claude Sonnet 5.6 tasks (`4/10` historical official resolutions, `10/10` applied patches, `\$1.061672` total spend) proves that the 6 historical non-resolutions break down into **three distinct, independently verified root-cause buckets**:

| Root-Cause Bucket | Count (of 6 Non-Resolved) | Exact Tasks | Primary Origin | Empirical Proof |
|---|---:|---|---|---|
| **Evaluation Harness False-Negatives (RC-01)** | **3** | `psf__requests-1766`, `astropy__astropy-8707`, `pydata__xarray-3993` | Evaluation Infrastructure | Offline base-vs-patch Docker replay (`harness_replay_evidence.json`) confirmed **100% of required `fail_to_pass` tests flipped `FAILED -> PASSED` with `0` new regressions** on all 3 tasks; only pre-existing base container failures caused `exit_code == 1`. |
| **Patch Safety / `test_patch` Collision (RC-02)** | **1** | `scikit-learn__scikit-learn-10297` | GraphLox Planning / Patch Policy | Offline Docker replay stripping only the unrequested `test_ridge.py` hunk from Claude's saved patch yielded **`exit_code = 0` (`29 passed, 1 xfailed`)**, including `test_ridge_classifier_cv_store_cv_values`. |
| **Genuine GraphLox Retrieval Misses (RC-03, RC-04)** | **2** | `django__django-13512`, `matplotlib__matplotlib-25479` | GraphLox Retrieval Engine | Complete BM25F -> `_rank` -> packing traces proved `galleries/` + `tools/` + `.pyi` unattenuated noise crowded out `cm.py` (#8) & `colors.py` (#12), while `lexical_top_k=80` node cutoff + package re-export gap dropped `admin/utils.py` (raw rank #48). |

**Honest Reporting Rule:** Historical campaign metrics (`4/10` under the v1 harness) are **never** retroactively overwritten. The offline replay evidence is reported separately to isolate true system bottlenecks and verify our new isolated `v3.2` corrections.

---

## 2. Isolated Versioned Corrections Implemented (`v3.2.0-bottleneck-rc1`)

All corrections live strictly inside `src/graphlox/product/v32_bottleneck_corrections/` (zero modifications to frozen `v3.1` or any of the 41 protected files):

1. `swebench_evaluator.py` (RC-01): Per-test pytest/Django parser requiring 100% `fail_to_pass` PASS + `0` new regressions relative to base.
2. `patch_safety_policy.py` (RC-02): Configurable `TestFileWritePolicy` (`PRODUCTION_ONLY_REJECT`, `PRODUCTION_ONLY_STRIP`, `ALLOW_TESTS`).
3. `retrieval_fixes.py` (RC-03, RC-04): `V32RetrievalRefiner` attenuating `/galleries/`, `/tools/`, `.pyi`, re-normalizing `lex_norm` against top production hits, stripping URLs + boosting titles, and capping nodes per file across a wide top-200 lexical pool. Offline verification preserved **100.0% Dev recall** and lifted `cm.py` `#8 -> #4`, `colors.py` `#12 -> #6`, and `admin/utils.py` `NOT_IN_RANKED -> #26`.
4. `planning_fixes.py` (RC-05): Keeps test paths out of `affected_files` and disables completeness enforcement on unparsed fallback plans.

All **4 / 4 new deterministic unit tests** and the full offline pytest suite pass cleanly.
