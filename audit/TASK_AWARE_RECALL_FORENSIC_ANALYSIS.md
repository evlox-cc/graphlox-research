# GraphLox Task-Aware Engine (`v2.0.0`) — Forensic Retrieval Recall Analysis

**Date**: 2026-12-27  
**Engine Audited**: `src/graphlox/product/` (`v2.0.0-task-aware`)  
**Mode**: Strict Read-Only Forensic Diagnosis (Zero LLM API Calls, Zero Frozen File Modifications)

---

## 1. Executive Summary

Forensic tracing of every missed gold file across the **5 Development tasks** (`50.0%` baseline mean gold-file recall) and **5 Held-Out/Diagnostic tasks** (`30.0%` baseline mean gold-file recall; note `matplotlib-24870` improved from `0%` to `50%` after the `IMPORT`/`MODULE` filter added during unit test hardening) reveals that **the dominant cause of missed gold files is NOT indexing or parsing failure — 12 of 13 missed gold files were indexed and had symbols extracted, and 9 of 13 were ALREADY discovered by `HybridCandidateDiscovery` or `TaskAwareDependencyExpander` before being dropped by `TokenBudgetManager` as `budget_exceeded`!**

| Root Failure Pattern | Missed Gold Files Affected | Primary Mechanism |
|---|---:|---|
| **`TOKEN_BUDGET_FAILURE` / `RANKING_FAILURE` (File Starvation)** | **9 / 13** | Single high-scoring files consumed 2,500–3,500 tokens across multiple large symbols, starving out top-15 to top-100 distinct files already discovered/expanded. |
| **`TASK_UNDERSTANDING_FAILURE` (Bare Filename & `IMPORT` Noise)** | **4 / 13** | `_extract_repo_vocabulary()` polluted `symbol_candidates` with `SymbolType.IMPORT` nodes (including `examples/`), and bare filename mentions like `sessions.py:313` were not resolved to `file_candidates`. |
| **`CLI_DISCOVERY_FAILURE` / `STRING_LITERAL_DISCOVERY_FAILURE`** | **2 / 13** | CLI flags (`--enable-cache`, `bad-names-rgxs`), config keys, env vars, and error messages stored as AST string literals are not indexed. |
| **New File Added by Gold Patch (Unretrievable at `base_commit`)** | **1 / 13** | `astropy/coordinates/builtin_frames/itrs_observed_transforms.py` does not exist at `base_commit` (`indexed=False`). |

---

## 2. Per-File Forensic Diagnosis — Development Set (5 Qwen Tasks)

| Task ID | Missed Gold File | Indexed? | Symbols | Discovery Rank / Score | Expansion Rank | Omission Reason | Primary Failure Category | Concrete Evidence |
|---|---|---|---:|---|---|---|---|---|
| `django__django-16256` | `django/contrib/contenttypes/fields.py` | Yes | 71 | **#30** (`0.6515`) | None | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | `GenericRelatedObjectManager.{set,update_or_create}` discovered in top 30, starved by large blocks from `related_descriptors.py` and `query.py`. |
| `sphinx-doc__sphinx-8551` | `sphinx/util/docfields.py` | Yes | 27 | **#14** (`0.5502`) | None | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | Exact gold symbol `Field.make_xrefs` / `Field.make_xref` discovered at rank #14, starved by `c.py`, `cpp.py`, `rst.py` lexical collisions. |
| `sympy__sympy-19783` | *(None — 2/2 retrieved)* | — | — | — | — | — | — | `100.0%` recall (`dagger.py` & `operator.py` both retrieved). |
| `pydata__xarray-3305` | `xarray/core/variable.py` | Yes | 133 | **#37** (`0.5547`) | **#5** (`0.4178`, confirmed `CALLS`) | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | Exact gold symbol `Variable.quantile` found by BOTH discovery (#37) and confirmed `Dataset.quantile -> Variable.quantile` call edge (#5), then dropped due to budget exhaustion. |
| `pylint-dev__pylint-8898` | `pylint/config/argument.py` | Yes | 41 | **#7** (`0.6159`) | **#1** (`0.4746`, confirmed `CALLS`) | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | Ranked #7 in discovery AND #1 in confirmed dependency expansion (`_convert_option_to_argument -> argument.py`), dropped because `arguments_manager.py` + checkers filled 4K budget. |
| `pylint-dev__pylint-8898` | `pylint/utils/utils.py` | Yes | 34 | #132 (`0.4835`) | None | `budget_exceeded` | **`CLI_DISCOVERY_FAILURE`** | Issue references CLI option `bad-names-rgxs` (a string literal/config key) without naming `_check_csv` in `utils.py`; ranked #132 and dropped. |
| `pylint-dev__pylint-8898` | `pylint/utils/__init__.py` | Yes | 6 | Not in top 200 | None | — | **`IMPORT_RELATIONSHIP_FAILURE`** | Re-export `__init__.py` containing only imports (6 symbols); filtered out by `IMPORT`/`MODULE` filter. |

---

## 3. Per-File Forensic Diagnosis — Held-Out / Diagnostic Set (5 Stage 1 Tasks)

*(Note: Because these 5 tasks are inspected here to diagnose engine weaknesses, they will be relabeled **Diagnostic Set B** after tuning, and a separate **Untouched Set C** of 5 Stage 2 tasks will be used for clean held-out validation.)*

| Task ID | Missed Gold File | Indexed? | Symbols | Discovery Rank / Score | Expansion Rank | Omission Reason | Primary Failure Category | Concrete Evidence |
|---|---|---|---:|---|---|---|---|---|
| `matplotlib__matplotlib-24870` | `lib/matplotlib/tri/_tricontour.py` | Yes | 11 | #98 (`0.3902`) | None | `budget_exceeded` | **`RANKING_FAILURE`** | `TriContourSet._contour_args` discovered at #98, outranked by `examples/` import noise in `sym_candidates` and large `contour.py` blocks. |
| `psf__requests-1724` | `requests/sessions.py` | Yes | 37 | #142 (`0.3858`) | None | `budget_exceeded` | **`TASK_UNDERSTANDING_FAILURE`** | Issue explicitly cites `sessions.py:313`, but `_PATH_RE` required a `/` separator so `sessions.py` was not matched to `requests/sessions.py` in `file_candidates`. |
| `pytest-dev__pytest-10081` | *(None — 1/1 retrieved)* | — | — | — | — | — | — | `100.0%` recall (`src/_pytest/unittest.py` retrieved). |
| `scikit-learn__scikit-learn-25102` | `sklearn/base.py` | Yes | 79 | #50 (`0.3633`) | **#10** (`0.2328`, confirmed `CALLS`) | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | Discovered (#50) and expanded via confirmed `CALLS` edge (#10), dropped due to single-file budget hogging. |
| `scikit-learn__scikit-learn-25102` | `sklearn/feature_selection/_base.py` | Yes | 19 | Not in top 200 | None | — | **`SYMBOL_DISCOVERY_FAILURE`** | Issue describes generic `set_output` / `dtypes` preservation without naming `feature_selection`; low lexical overlap with `_base.py`. |
| `astropy__astropy-13398` | `astropy/coordinates/builtin_frames/intermediate_rotation_transforms.py` | Yes | 30 | #92 (`0.3810`) | None | `budget_exceeded` | **`TOKEN_BUDGET_FAILURE`** | Exact gold symbol `tete_to_itrs_mat` discovered at #92, omitted on budget. |
| `astropy__astropy-13398` | `astropy/coordinates/builtin_frames/__init__.py` | Yes | 31 | Not in top 200 | None | — | **`IMPORT_RELATIONSHIP_FAILURE`** | Pure package re-export `__init__.py`; skipped by `IMPORT`/`MODULE` filter. |
| `astropy__astropy-13398` | `astropy/coordinates/builtin_frames/itrs_observed_transforms.py` | **No** | 0 | N/A | N/A | — | **`INDEXING_FAILURE` (New file in gold patch)** | File does not exist at `base_commit`; created by the gold patch itself (unretrievable by any static retriever). |

---

## 4. Evidence-Backed, Generalizable Fixes to Implement

All four fixes generalize to ANY Python repository (zero task-specific rules, zero frozen research edits, 100% source accuracy preserved):

1. **Fix 1 — Clean Task Understanding (`task_understanding/engine.py`)**:
   - Exclude `SymbolType.IMPORT`, `SymbolType.MODULE`, and `examples/`/`docs/` noise from `_extract_repo_vocabulary()` so `symbol_candidates` contain real definitions.
   - Extract bare filename mentions (`foo.py`, `foo.py:123`) and match them against indexed `SourceFile.relative_path` basenames into `file_candidates`.
   - Extract CLI flags (`--flag-name`, `-f`), kebab-case config keys (`foo-bar-baz`), and UPPER_SNAKE environment variables (`ENABLE_CACHE`) as explicit `search_terms` and `cli_or_config_literals`.
2. **Fix 2 — Filtered AST String-Literal / CLI / Config / Env / Error-Message Indexing (`literal_index.py` + `discovery.py`)**:
   - Extract filtered, high-signal string literals (CLI options `--...`, kebab/snake config keys, `ENV_VAR` names, URL/route paths `/...`, and error-message tokens) from indexed non-test Python files via AST, bound to exact `(symbol_id, file_id, line_no)` and verified `content_hash`.
   - Add a dedicated `string_literal` channel in `HybridCandidateDiscovery` (avoiding arbitrary noisy strings or generated/doc files).
3. **Fix 3 — Two-Pass Diversity-Aware Token Budget Allocation (`ranking.py`)**:
   - **Pass 1 (File Diversity)**: Select the highest-ranked block per distinct file first (capping initial single-file verbatim allocation at `min(900, token_budget // 3)` tokens, gracefully degrading oversized classes to `summary_only` in Pass 1 so one giant 1,500-token file cannot starve out ranks #2–#10!).
   - **Pass 2 (Depth Fill)**: Spend remaining budget on additional blocks from top-ranked files.
4. **Fix 4 — Confirmed-Edge Dependency Boost (`ranking.py`)**:
   - Give candidates supported by BOTH discovery AND a confirmed `CALLS`/`INHERITS`/`IMPORTS` edge from a top seed (like `Variable.quantile`, `argument.py`, `sklearn/base.py`) stronger ranking priority so confirmed call targets don't get buried behind noisy lexical matches.
