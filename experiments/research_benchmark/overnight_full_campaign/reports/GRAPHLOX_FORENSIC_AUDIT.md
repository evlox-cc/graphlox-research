# GraphLox Overnight Campaign — Comprehensive Forensic Audit

**Campaign ID**: `graphlox_overnight_20261228`  
**Date**: 2026-12-28  
**Audited Codebase**: `src/graphlox/product/` (`v2.6.0-repo-intel`, `v2.7.0-hybrid`) and historical benchmark records (`experiments/research_benchmark/`, `research/phase4_execution/`).

---

## 1. Audit of All 12 Prior Concerns

| # | Concern Audited | Source & Raw Data Inspected | Status | Verified Finding |
|---:|---|---|---|---|
| 1 | v2.6 score saturation & alphabetical tie-break | `repo_intel.py:173-209`, `v26_forensic_audit_data.json` | **CONFIRMED** | Score caps at `1.08`; `99.4%` of nodes match on `django-11138`; alphabetical sort pushes `django/db/*` below `django/contrib/*` (`21/27` misses at 2K). |
| 2 | Missing source-body & literal indexing in v2.6 | `repo_intel.py`, `literal_index.py` | **CONFIRMED** | `RepoIntelligenceEngine` indexed only `name`/`qname`/`file_path`; `FilteredLiteralIndex` was only wired to legacy `CodeGraph`. |
| 3 | Graph expansion & hub effects | `repo_intel.py:340-358`, `v27/hybrid_ranking.py` | **CONFIRMED** | v2.6 used flat `0.72`/`0.65` multipliers without `EvidenceType` or hub damping; v2.7 introduced `1/log2(2+deg)` + `EvidenceType` weighting. |
| 4 | Context fragmentation & missing imports | `v26_forensic_audit_data.json`, `v27/context_packer.py` | **CONFIRMED** | v2.6 averaged `14.8` lines/snippet with repeated 7-line banners vs BM25 `54.2` lines; v2.7 merges contiguous spans + prepends file imports. |
| 5 | Retrieval latency & repeated regex splitting | `v26_forensic_audit_data.json`, `v27_scalability_profile.json` | **CONFIRMED** | `96.7%` of v2.6 latency (`792–1,309 ms`) came from unindexed O(N) `split_identifier()`. v2.7 SQLite packed postings cut BM25F search to `16.45 ms` on Django (`281.1 ms` warm context). |
| 6 | Context packing & file coherence | `v27/context_packer.py`, `ablation_results.json` | **CONFIRMED** | File-coherent packing + diversity caps gave `+11.3pp` recall at 4K (`49.5%` vs `38.2%`), though at 2K `v27_no_diversity` had higher F1 (`0.404` vs `0.317`). |
| 7 | v2.7 graph expansion behavior across budgets | `v27/ablations/ablation_results.json` | **CONFIRMED** | Graph expansion improved **every** metric at 4K (`+2.8pp` prec, `+2.5pp` recall, `+0.030` F1), yet pulled secondary dependencies ahead of primary seeds at tight 2K (`-5.3pp` recall). **Actionable for v2.8**: budget-adaptive graph weight! |
| 8 | v2.7 patch hunk arithmetic failures (`6/10` on 7B) | `v27/model_runs/phase9_30runs/*__C_graphlox_v27.json`, `v27/context_packer.py:165-171` | **CONFIRMED** | Two causes: (a) inline `# enclosing class` and `...` gap markers inserted inside `SOURCE:` break line continuity for raw unified diff generation; (b) 7B local Q4_K_M models struggle on multi-hunk arithmetic (`@@ -7,+7 @@` off by 1–3 lines). **Actionable for v2.8**: move enclosing-class metadata into header & keep `SOURCE:` blocks strictly contiguous verbatim lines! |
| 9 | Retrieval quality vs coding-agent success gap | `phase9_30runs_summary.json` | **CONFIRMED** | v2.7 beat BM25 on retrieval at 2K (`36.2%` vs `30.3%` recall; `25.0%` vs `13.5%` sym recall) yet trailed on 7B applied patches (`2/10` vs `4/10`) due to `6/10` hunk validation failures. Testing frontier models (`claude-sonnet-5.6` + `deepseek-v3.2`) directly tests whether retrieval gains convert into real resolutions when the 7B hunk-arithmetic floor is removed! |
| 10 | Historical Phase 4 dataset-count discrepancies | `research/datasets/phase_4_dataset_manifest.json` | **CONFIRMED** | Manifest contains exactly `80` verified tasks across `12` repos; all `80` have local snapshots and Docker images. Earlier 5-task and 10-task pilots were subsets. |
| 11 | Missing hidden SWE-bench `test_patch` diffs | `research/phase4_execution/swebench_test_patches.json` | **RESOLVED / CORRECTED** | **Major Audit Discovery**: All **80 official SWE-bench `test_patch` diffs** ARE present under the top-level `"test_patches"` key of `swebench_test_patches.json`! Earlier Phase 1/6/9 scripts mistakenly checked `tid in tp` instead of `tid in tp["test_patches"]`. This campaign applies the official `test_patch` inside every SWE-bench Docker container to measure **true `fail_to_pass` task resolution**! |
| 12 | Historical performance comparability | `audit/V24_PERFORMANCE_COMPARISON.md`, `v27_scalability_profile.json` | **CONFIRMED** | `pylint-dev__pylint-8898` (`2,192` files) was used in v2.3 vs `pylint-6528` (`1,455` files) in v2.4/v2.7; this campaign uses identical repository snapshots across all repeated timing trials. |
