# GraphLox v3.3 — Baseline Inventory & Integrity Audit

**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Audit Scope:** Complete pre-modification inspection of Frozen `v3.1`, `v3.2` workspace & `FROZEN_V32_MANIFEST.json`, Claude Sonnet 5.6 evaluation artifacts, Post-Claude root-cause audit, `v3.2` post-expansion context-quality audit, unit tests (`247/247`), Docker replay logs, and Git state.

---

## 0. Mandatory Pre-Modification Checksum & Manifest Verification

1. **Original 41 Protected & Frozen Checksums (`41 / 41 OK`):**
   - `experiments/research_benchmark/environment/protected_checksums.json`: **11 / 11 OK** (`ADCO v1.1`, `ADCO v1.2.1`, Spec 37, Phase 4 manifests, `swebench_test_patches.json`, Django v2 tasks/labels).
   - `experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json`: **3 / 3 OK** (`v2.8`).
   - `experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json`: **6 / 6 OK** (`v28-CR`).
   - `experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json`: **6 / 6 OK** (`v2.9`).
   - `experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json`: **9 / 9 OK** (`v3.0`).
   - `experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json`: **6 / 6 OK** (`v3.1`).
2. **Pre-Existing `v3.2` Manifest Discrepancy Found by Independent Verification (`RC-V33-00`):**
   - `experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json` (SHA-256 `a92e2ed83e444fc2d8fa05ba1f6449cd285b5657b4ddc8c9818850c37f41c601`) was frozen at `2026-12-29T11:35:18Z` (`17:05 IST`) with `7` files (`41 + 7 = 48` total checksums).
   - Subsequently, during the `v3.2` Context Packing Investigation (`17:08 IST`) and Post-Expansion Context Quality Audit (`17:13 IST`), `context_packer_v32.py` and `test_v32_context_packing.py` were added and **3 of the 7 files listed in `FROZEN_V32_MANIFEST.json` were modified in place** (`__init__.py`, `retrieval_fixes.py`, `v32_orchestrator.py`), while `4 / 7` (`patch_safety_policy.py`, `planning_fixes.py`, `swebench_evaluator.py`, `test_v32_bottleneck_corrections.py`) still match `FROZEN_V32_MANIFEST.json`.
   - **Action under Protection Rules 2, 3, and 4:** Neither `FROZEN_V32_MANIFEST.json` nor any file in `src/graphlox/product/v32_bottleneck_corrections/` or `experiments/research_benchmark/v32_final_release/` will be modified or overwritten. All 10 current `v3.2` files + `FROZEN_V32_MANIFEST.json` are locked at their exact pre-`v3.3` SHA-256 hashes below, and **100% of `v3.3` work is isolated in `src/graphlox/product/v33_engineering_campaign/`, `tests/unit/product/test_v33_*.py`, and `experiments/research_benchmark/v33_comprehensive_audit/`**.

### Pre-`v3.3` Locked `v3.2` Workspace Snapshot (Must Remain Byte-for-Byte Identical)

| Path | Pre-`v3.3` SHA-256 | Matches `17:05` `FROZEN_V32_MANIFEST.json`? |
|---|---|---|
| `experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json` | `a92e2ed83e444fc2d8fa05ba1f6449cd285b5657b4ddc8c9818850c37f41c601` | Manifest itself |
| `src/graphlox/product/v32_bottleneck_corrections/__init__.py` | `705a3737aa22b31c2e578a184319ed29203a2e5d6d09bdbe078000a28aee07b7` | Pre-existing drift (`17:08`) |
| `src/graphlox/product/v32_bottleneck_corrections/context_packer_v32.py` | `535341ae95e08614a64d56a3b9f7a1009142fae7ee618f02871c5990049d772e` | Added `17:08–17:13` |
| `src/graphlox/product/v32_bottleneck_corrections/patch_safety_policy.py` | `57c0d699de352aa91731a1a1b4eee741541f3554b84cfd8476c6f38409b6de58` | **YES (`OK`)** |
| `src/graphlox/product/v32_bottleneck_corrections/planning_fixes.py` | `91d43c8a1670cd81d5c18459aa579f3c7aa3ef21889972223ca5e5ee0373a4b0` | **YES (`OK`)** |
| `src/graphlox/product/v32_bottleneck_corrections/retrieval_fixes.py` | `b61a05f1e3f8b49e51b94b7769db94c38c6539f25cd1d2372816e4ba6ea06eea` | Pre-existing drift (`17:08`) |
| `src/graphlox/product/v32_bottleneck_corrections/swebench_evaluator.py` | `77328282209ea38048fd2ce5c0e4f4ac8377b9db28c4831dfa69977f2c2ffea7` | **YES (`OK`)** |
| `src/graphlox/product/v32_bottleneck_corrections/v32_orchestrator.py` | `9db3a4607a86c6999e2467f6d886538c16f1084afecd86559d0c130ffed5518b` | Pre-existing drift (`17:13`) |
| `tests/unit/product/test_v32_bottleneck_corrections.py` | `a29343d93e78da13e1fa1a7067da0a5bbc2366b53d84096cf5d02ecf069376dd` | **YES (`OK`)** |
| `tests/unit/product/test_v32_context_packing.py` | `b6b76f3e8234836ff2c7697366e0cb2d75e5ca372237a676b513caafe277449b` | Added `17:08–17:13` |

*(No `v3.3` directory existed prior to this inventory.)*

---

## A. Existing Implementation Architecture

1. **Indexing & Storage (`v2.7`–`v2.9`, Frozen):**
   - `DeltaRepoGraphStore` (`src/graphlox/product/v29_debug/delta_graph_store.py`): SQLite-backed node/edge graph (`FILE`, `CLASS`, `FUNCTION`, `METHOD`, etc.; `IMPORTS`, `CALLS`, `INHERITS`, `TESTS`).
   - `IncrementalLexicalStore` (`src/graphlox/product/v28_coding_reliability/incremental_lexical.py`): Per-unit (`<= 100` lines, chunked at `60` lines / `30` stride) BM25F + literal postings over `sym`, `path`, `body`, `lit`.
   - `V29DebugEngine` (`src/graphlox/product/v29_debug/engine.py`): Executes `search_bm25f`, 1-hop SQLite graph neighbor expansion (`lex_norm >= 0.35`, `max_seeds=8`), hub damping, vendor/doc attenuation, and `BalancedCodingContextPacker`.
2. **Multi-Step Coding Workflow (`v3.0`–`v3.1`, Frozen):**
   - Step 1: `IssueAnalyzer` (`v30_coding_intelligence/issue_analyzer.py`).
   - Step 2: `RepositoryExplorer` + `FiveTierContextOrganizer.explore_without_dilution` (`v31_context_investigation/context_organizer.py`).
   - Step 3A: `MultiFilePlanner` (`v31_context_investigation/multifile_planner.py`).
   - Step 3B: `FiveTierContextOrganizer.organize_5tier_context` (Tier 1 target functions `55%` cap, Tier 2 class/imports `18%` cap, Tier 3 dependencies/impl, Tier 4 tests, Tier 5 docs).
   - Step 4–6: `extract_search_replace_blocks_v29` -> `compile_search_replace_to_diff_v29` -> `ValidationEngine` (isolated git worktree + AST syntax + optional base-repo Docker tests) -> `RevisionController`.
3. **Post-Claude Bottleneck Layer (`v3.2`, Locked):**
   - `V32RetrievalRefiner` (`retrieval_fixes.py`) + `V32BudgetedContextPacker` (`context_packer_v32.py`, 5-file `(0.30, 0.25, 0.20, 0.15, 0.10)` schedule).
   - `filter_production_affected_files` + `should_enforce_multifile_completeness` (`planning_fixes.py`).
   - `TestFileWritePolicy` (`patch_safety_policy.py`).
   - `SWEBenchTestEvaluator` (`swebench_evaluator.py`).

---

## B. Newly Confirmed Bugs Discovered by Direct Code & Log Audit

1. **BUG-V33-01 (`swebench_evaluator.py:119` & `v32_harness_replay_results.json:46-50` — Unittest Summary Line Parsed as Fake Failed Test ID):**
   - Python `unittest` / Django runner prints `FAILED (failures=1)` or `FAILED (failures=2, errors=1)` on its summary footer. `parse_test_outcomes()` checks `if s.startswith("FAILED "): tid = s[7:]...`, turning `"(failures=1)"` into a fake test ID (`"failed_tests": ["(failures=1)"]` in `v32_harness_replay_results.json`!). If a base container has `FAILED (failures=2)` and a valid fix reduces failures to `FAILED (failures=1)` (1 pre-existing failure), `"(failures=1)" not in {"(failures=2)"}` triggers a **false `new_regressions` entry and falsely marks a resolved Django task as unresolved**!
2. **BUG-V33-02 (`swebench_evaluator.py:294` — Unchecked `git apply model.patch;` in Docker Runner):**
   - `_exec_container` runs `apply_m = "git apply /tmp/p/model.patch; "` using `;` instead of `&&` or an explicit exit sentinel. If `model.patch` fails to apply in Docker, execution silently proceeds to apply `test.patch` and run tests against the unpatched container.
3. **BUG-V33-03 (`swebench_evaluator.py:109-129, 198-206` — Missing Inline `pytest -v` Parser & Missing Explicit `INCONCLUSIVE` Verdict):**
   - `parse_test_outcomes()` only parses `-rA` summary lines (`PASSED <id>`), missing inline `pytest -v` lines (`path/test.py::test_fn PASSED [ 25%]`). Moreover, if `exit_code == 0` with `0` parsed tests (malformed/empty output or 0 collected items), `environment_failure` stays `False` and `SWEBenchEvalResult` lacks a transparent tri-state verdict (`RESOLVED` / `UNRESOLVED` / `INCONCLUSIVE`).
4. **BUG-V33-04 (`retrieval_fixes.py` & `context_builder.py` — Deprecated Wrapper Functions Outranking Actual Class/Method Implementations):**
   - On `matplotlib__matplotlib-25479`, `lib/matplotlib/cm.py` contains both deprecated `@_api.deprecated("3.7", ...) def register_cmap(...)` (`L222`) and `class ColormapRegistry: def register(...)` (`L106`). Because `register_cmap` repeats `cmap`/`register`/`colormap` heavily in its deprecation docstring, its unit outranks `ColormapRegistry.register`, so `cm.py` delivers `L220–245` (`0%` gold-line coverage!).
5. **BUG-V33-05 (`retrieval_fixes.py:175-210` — Lexical-Only Re-Export Heuristic Instead of Real AST `__init__.py` Re-Export Provenance):**
   - `v3.2` used a heuristic BM25F co-occurrence query (`enable_reexport_cooccurrence`) rather than parsing real Python `__init__.py` re-exports (`from .fields.json import JSONField`) and caller attribute references (`models.JSONField`), leaving `django/contrib/admin/utils.py::display_for_field` at rank `#26–#27` (never packed).
6. **BUG-V33-06 (`context_packer_v32.py` & `context_organizer.py` — Rigid 5-File Rank-Decay Caps & Tier 1/2 Budget Starvation of Companion Files):**
   - Fixed `(0.30, 0.25, 0.20, 0.15, 0.10)` caps always slice top-3 files down to `780 / 650 / 520` tokens even when slots `#4–#5` have low relevance confidence (costing `-7.3 pp` Dev gold-line coverage and `-242` Dev relevant tokens vs `v3.1`), let test files occupy rank `#2` (`django-13512`), and let Step 3 Tier 1+2 consume `2,426 / 3,700` tokens on top-2 files before companion gold files (`card.py` at rank `#5`, `indexing.py` on `xarray-3095`) get method-body coverage.
7. **BUG-V33-07 (`multifile_planner.py:211-265` — Silent Weak 2-File Heuristic Fallback & Unrepaired Truncated JSON Plans):**
   - When `plan_parse_ok == False` (`4/10` Claude runs due to verbose JSON truncation), `MultiFilePlanner` silently substitutes `impl_candidates[:2]` with dummy `"Apply minimal fix."` text instead of attempting deterministic truncated-JSON repair or explicitly flagging `FALLBACK_DEGRADED` status and verifying companion dependencies.
8. **BUG-V33-08 (`patch_safety_policy.py` & `patch_pipeline.py` — Missing Hunk Overlap / Duplicate Hunk & Context-Line Verification Audit Record):**
   - `validate_unified_diff_v29` checks `seen_files` for duplicate `+++ ` headers, but does not reject overlapping hunks within the same file, nor does `TestFileWritePolicy` distinguish user-requested test tasks from unrequested test edits with a full structured audit record (original output, parsed diff, transformation/rejection log, changed files, rollback verification, post-apply `git diff`).

---

## C. Previously Fixed Bugs (Verified Working)

- **RC-01 (Core F2P / Pre-existing Failure Separation):** Verified via Docker replay on `requests-1766`, `astropy-8707`, and `xarray-3993`.
- **RC-02 (Basic `TestFileWritePolicy` Blocking `test_ridge.py`):** Verified via Docker replay on `scikit-learn-10297` (`29/29` passed once `test_ridge.py` was blocked).
- **RC-03A/B (`/galleries/`, `/tools/`, `.pyi` Attenuation & Production `lex_norm`):** Eliminated gallery/tool slot theft on `matplotlib-25479` (`cm.py` `#8 -> #4`, `colors.py` `#12 -> #6`).
- **RC-04B (Per-file-capped Wide Lexical Pool):** Lifted `admin/utils.py` from `NOT_IN_RANKED` into the ranked candidate list (`#26`).
- **RC-05 (`should_enforce_multifile_completeness` Guard):** Stopped false multi-file retry loops when `plan_parse_ok == False`.
- **Post-Expansion Bug B (`_explore_v32` Score-Order Preservation):** Restored score ordering instead of alphabetical `selected_files` ordering.

---

## D. Partially Resolved Issues

- **Context Packing Depth vs. Breadth:** `v3.2` 5-file packer recovered Validation `GLine` (`29.6% -> 40.5%`) and lifted Validation `FRec` (`50% -> 70%`), but still regresses on Development `GLine` (`24.2% -> 16.9%`), Development `Sym` (`64.5% -> 60.5%`), and Validation `Sym` (`67.5% -> 57.5%`).
- **`matplotlib-25479` Symbol Localization:** `cm.py` enters final context (`50%` file recall), but on deprecated `register_cmap` (`0%` gold-line coverage), and companion `colors.py` (`Colormap.__copy__`) falls outside the 5-file cap.
- **`xarray-3095` Step 2 → Step 3 Drop:** `indexing.py` is retrieved in Step 2 (`100%` recall) but dropped in Step 3 (`50%` final recall).

---

## E. Remaining Structural Limitations

- Fixed Step 2 (`2,600` tok) and Step 3 (`3,700` tok) budgets create an inherent physical ceiling when large classes/methods span 150+ lines across multiple files (budgets will **not** be increased).
- Offline evaluation measures exact context, planning, patch-safety, and evaluator behavior deterministically, whereas actual LLM patch generation differences require a future authorized live matched A/B run.

---

## F. Files Permitted to Change / Create (`v3.3` Strictly Isolated)

- **New isolated `v3.3` product package:** `src/graphlox/product/v33_engineering_campaign/` (all `v3.3` retrieval, AST re-export provenance, adaptive context packer & organizer, structured planner, atomic patch safety pipeline, hardened tri-state evaluator, and `V33CandidateOrchestrator`).
- **New isolated `v3.3` unit & adversarial test suites:** `tests/unit/product/test_v33_*.py`.
- **New isolated `v3.3` benchmark, replay & audit directory:** `experiments/research_benchmark/v33_comprehensive_audit/` (all 12 required reports, manifest, scripts, and raw JSON/log evidence).

---

## G. Files That Must Remain 100% Untouched

- All 11 core protected research artifacts (`ADCO v1.1`, `ADCO v1.2.1`, Spec 37, Phase 4 manifests, `swebench_test_patches.json`, Django v2 tasks/labels).
- All frozen historical versions: `v2.7`, `v2.8` (`3` checksums), `v28-CR` (`6` checksums), `v2.9` (`6` checksums), `v3.0` (`9` checksums), and **Frozen `v3.1`** (`6` checksums, including all prompts).
- **Locked `v3.2` workspace & release:** `src/graphlox/product/v32_bottleneck_corrections/*`, `tests/unit/product/test_v32_*.py`, `experiments/research_benchmark/v32_final_release/*` (including `FROZEN_V32_MANIFEST.json`), `v32_candidate_verification/*`, `v32_context_packing_investigation/*`, `v32_post_expansion_audit/*`.
- All historical experiment outputs (`claude_sonnet_56_evaluation/*`, `post_claude_bottleneck_audit/*`, `overnight_full_campaign/*`).
- **40-task Held-Out dataset** (must never be read, inspected, executed, or tuned against).
