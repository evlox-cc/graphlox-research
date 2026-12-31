# GraphLox — Final Verification Report (`v29-source-debug-candidate-01`)

**Date**: 2026-12-28 | **Git Branch**: `main` | **Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Phase 7 Final Integrity Verification

- **Complete Offline Unit Suite**: **`235 / 235` PASSED** (`0` failed, `0` skipped).
- **Protected Research Checksums**: **`11 / 11` MATCH** (`ADCO v1.1`, `ADCO v1.2.1`, `Spec 37`, frozen Phase 4 datasets).
- **Frozen `v28-research-candidate-01` Checksums**: **`3 / 3` MATCH**.
- **Frozen `v28-coding-reliability-candidate-01` Checksums**: **`6 / 6` MATCH**.
- **Frozen `v29-source-debug-candidate-01` Checksums**: **`6 / 6` MATCH** (`integrity/frozen_v29_checksums.json`).
- **Protected Git Diff Check**: Zero protected research files, zero v2.6/v2.7/v2.8/v28-CR files modified.
- **Paid API Calls / Model Purchases**: **ZERO** (`\$0.00` spent in this entire investigation).

---

## 2. Direct, Honest Answers to All 8 Required Final Questions

1. **What was actually broken?**
   - **Incremental persistence (`storage.py:_save_sqlite()`)**: Every 1-file Django edit rewrote all `36,146` nodes and `126,920` edges into a new 60 MB SQLite DB (`~4.2 s` wasted on top of `~5.5 s` lexical rebuild).
   - **Context packing (`v28_coding_reliability/context_builder.py`)**: `per_file_cap=0.48` at 4K starved files #3–#4 (`54.5% -> 46.6%` 4K recall), `per_file_cap=0.68` at 2K dropped `contour.py` on `matplotlib-24870`, and `_drill_down_python_spans()` called `ast.parse()` up to 6× per file.
   - **Patch extraction & diagnostics (`v28_coding_reliability/patch_pipeline.py`)**: Rigid `>>>END` regex missed valid `<<<END` edits (`matplotlib-14623`), degenerate repetition loops (`matplotlib-25479`) and truncated blocks (`seaborn-3187`) were unclassified, and partial multi-edit rollbacks lacked explicit telemetry.
   - **Downstream model reasoning (`qwen2.5-coder:7b`)**: Even when patches cleanly applied and ran official SWE-bench Docker tests, `7B` failed `11/12` (`91.7%`) due to `5` missing-second-file misses + `6` pure 7B logic errors.

2. **Which source files were changed (isolated new candidate only)?**
   - Created `src/graphlox/product/v29_debug/{__init__.py, delta_graph_store.py, context_builder.py, engine.py, patch_pipeline.py}` and `tests/unit/product/test_v29_debug.py`. Zero existing tracked or frozen files modified.

3. **What fixes were implemented?**
   - **`SD-01`**: `BalancedCodingContextPacker` (`per_file_cap=0.56` @ 2K, `0.36` @ 4K, per-file cached `ast.parse`, AST class/file drill-down, strict non-prod triggers).
   - **`SD-02`**: Delimiter-resilient `extract_search_replace_blocks_v29()`, `detect_repetition_or_truncation()`, atomic multi-edit `compile_search_replace_to_diff_v29()` with `EditDiagnostic` & `partial_failure_rolled_back`, and `validate_unified_diff_v29()`.
   - **`SD-03`**: `DeltaRepoGraphStore.save_delta()` (`O(changed_rows)` atomic WAL SQLite transactions) paired with `IncrementalLexicalStore` + dual-corrupt DB crash recovery.

4. **Which tests passed and failed?**
   - **Offline unit & edge-case tests**: **`235 / 235` PASSED** (`4/4` new `test_v29_debug.py` covering indentation, missing/duplicate anchors, multi-file real `git apply`, partial rollbacks, invalid/truncated diffs, repetition loops, rename/delete/multi-file sync, dual-corrupt recovery, and clean-rebuild equivalence).
   - **Official SWE-bench Docker tests (`v29_debug + P3`)**: `5 / 15` applied & executed across Dev 5 (`1/5`), Val 5 (`2/5`), Held-Out 5 (`2/5`); **`0 / 15` passed official `fail_to_pass` tests** (all 5 applied patches failed `fail_to_pass` logic; `v28-CR + P3` passed `1/15`, `sklearn-10297`).

5. **Did official task resolution improve?**
   - **NO.** Under local `qwen2.5-coder:7b` (`Q4_K_M`, 2K budget), official `fail_to_pass` task resolution remained `0/5` on Validation and `0/5` on Held-Out across all three systems (`Frozen v2.8`, `v28-CR`, `v29_debug`), with only `1` total resolution (`scikit-learn__scikit-learn-10297`) achieved by `v28-CR + P3` on Dev.

6. **Did the improvement generalize?**
   - **Engineering & Context Quality — YES (Generalized across all 3 splits & 80 tasks)**:
     - **2K Context Quality (`N = 80`, 12 repos)**: `v29_debug` beat BOTH Frozen `v2.8` and `v28-CR` across **all 3 splits** (`File Recall 40.0% -> 44.9%`, `File F1 0.321 -> 0.384`, `Gold-Sym Line Coverage 11.2% -> 14.2%`, `Held-Out 40 Line Coverage 14.5% -> 18.5%`, `Irrelevant Ratio 67.8% -> 62.2%`).
     - **4K Recall Recovery (`N = 80`)**: Recovered `+6.7 pp` over `v28-CR` (`46.6% -> 53.3%`, within `1.2 pp` of Frozen `v2.8`'s `54.5%`).
     - **Patch Pipeline (`SD-02`)**: Rescued `matplotlib-14623` on Held-Out (`7/20 -> 8/20` replay; `2/5` Held-Out applied vs `v28-CR` `1/5`).
     - **Incremental Persistence (`SD-03`)**: Cut 1-file Django SQLite persistence by **`20×`** (`~9.7 s -> 483 ms`), total 1-file sync `10.15 s -> 3.55 s` (`2.86×` faster) with `100%` clean-rebuild graph & lexical equivalence.
   - **Downstream Coding Resolution (`7B`) — NO**: Did NOT translate into higher official `fail_to_pass` resolution on Validation or Held-Out.

7. **What limitations remain?**
   - Local `qwen2.5-coder:7b` (`Q4_K_M`) fails ~`92%` of cleanly applied multi-file patches on official SWE-bench tests; frontier hosted models (`Claude Sonnet`, `DeepSeek V3.2`) remain blocked by OpenRouter `HTTP 402` (`\$0.00` credits).
   - Single-turn 2K retrieval still covers only `14.2%` of gold-symbol lines (`20.6%` at 4K) — multi-turn MCP agent retrieval is needed for 2–4 file tasks.
   - In-memory `CrossFileResolver.resolve()` accounts for `3.07 s` of the remaining `3.55 s` 1-file Django sync (`SD-04`).

8. **Is the new candidate genuinely better than frozen v2.8?**
   - **YES as a retrieval, context-packing, patch-safety, and incremental-indexing engine** (better 2K File Recall `+4.9 pp`, better 2K F1 `+0.063`, better 2K Gold-Symbol Line Coverage `+3.0 pp`, `20×` faster incremental SQLite persistence, `2.86×` faster total 1-file Django sync with `100%` clean-rebuild equivalence, and hardened atomic patch pipeline).
   - **NOT YET PROVEN BETTER on end-to-end SWE-bench task resolution** (`0/10` on Val+Held-Out for both under `qwen2.5-coder:7b`); frontier-model + multi-turn evaluation is required to settle downstream resolution.

---

## 3. Complete Index of All 10 Reports

Saved in `experiments/research_benchmark/source_debug_campaign/reports/`:
1. `SOURCE_LEVEL_FORENSIC_AUDIT.md`
2. `ROOT_CAUSE_REGISTER.md`
3. `IMPLEMENTED_FIXES.md`
4. `PATCH_PIPELINE_TEST_REPORT.md`
5. `CONTEXT_QUALITY_TEST_REPORT.md`
6. `INCREMENTAL_INDEXING_TEST_REPORT.md`
7. `TASK_LEVEL_FAILURE_ANALYSIS.md`
8. `BEFORE_AFTER_BENCHMARK.md`
9. `REGRESSION_TEST_REPORT.md`
10. `FINAL_VERIFICATION_REPORT.md`
