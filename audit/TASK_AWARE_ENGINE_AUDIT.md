# GraphLox — Phase 0 Deep Existing Engine Audit

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Target Upgrade**: Separate, versioned Product Retrieval Engine (`src/graphlox/product/`, version `2.0.0-task-aware`)

---

## 1. Frozen Research Protection Boundary (Verified 11 / 11 SHA-256)

The following frozen research artifacts are **strictly read-only** and must NEVER be modified by the product engine upgrade:

| Artifact | Verified SHA-256 |
|---|---|
| `research/15_adco_v1_1_specification.md` | `581e408bb3b6424b2cabb93f171c70777a56408cb4a96afcecdc8e4e2793fc41` |
| `research/28_adco_v1_2_1_specification.md` | `22fe3805a742d13ae7e026384ee615e30a97771fd9a3aaa5b483189852119702` |
| `research/37_phase_4_preregistered_experiment_protocol.md` | `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` |
| `research/datasets/phase_4_dataset_manifest.json` | `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` |
| `research/phase4_execution/swebench_test_patches.json` | `e509efb128f930d1f0da1f8cfbdb2ae6a16db7789b96305bb75721d974c7b3f1` |
| `src/graphlox/intelligence/ppr.py` | `35eaeb467e1548b084b8cd16d57ebd77bb88e37664fbc35ab12d153df09aadc8` |
| `src/graphlox/optimization/engine.py` | `d386f57511a3eeeb36b294838707d08a2ca05350873311058221854bd5f35f97` |
| `src/graphlox/optimization/objective.py` | `88451d448ce6c275522efce3b16c88dd9ee2876e3d4bd0be070e792fb17a5c36` |
| `src/graphlox/adco_v121/models.py` | `1854f8062897e43caf76cc5773022a25ef69c4659e736cb712aefc57a4ef43d2` |
| Django `tasks.json` | `00277d243dcec9a85a291c7316b8ea69594c64bdea23d52d1c531078ae47c19b` |
| Django `evaluation_labels.json` | `345421fb123426f6b3907f1a4dade446dcc29a47f21fba685309709e198ae47a` |

All new product-engine capabilities will live strictly in `src/graphlox/product/` with zero imports from `src/graphlox/adco_v121/` or `src/graphlox/optimization/` back into `src/graphlox/product/`.

---

## 2. Existing Architecture Findings (Evidence-Backed)

| Question | Actual Finding in Existing Codebase |
|---|---|
| **1. What source info is already indexed?** | `src/graphlox/models/source_file.py` indexes `relative_path`, `content_hash` (SHA-256), `size_bytes`. `symbol.py` indexes line-independent `symbol_id`, `name`, `qualified_name`, `symbol_type`, `signature`, `parent_scope_id`. `source_span.py` indexes 1-based `start_line`, `end_line`, 0-based `start_byte`, `end_byte`, `source_hash`. `graph.py` stores `CONTAINS`, `IMPORTS`, `CALLS`, `INHERITS`, `REFERENCES` edges. |
| **2. What source info is missing?** | No structured natural-language `TaskSpec` (intent, entities, actions, concept/synonym expansion, uncertainty). No file-level import block extraction in rendered context. No surrounding lines above/below a symbol span. No live disk hash freshness check at render time. |
| **3. Are source line locations preserved internally?** | **YES** — `graph.get_span(symbol_id)` stores exact 1-based `start_line` and `end_line` plus `source_hash`. |
| **4. Does context rendering discard useful information?** | **YES (confirmed from 40-run Qwen artifacts, e.g. `run_b10f31aa45a1_att001/delivered_context.txt`)**: (a) `[T2]` blocks omit line numbers, imports, and bodies; (b) `[T3]` blocks show `L1444-L1449` in the header only, omit per-line numbers, omit surrounding lines, omit file imports, and **strip leading indentation on the first line** of methods (`def get_lookup_key(self)` at col 0 while its body is indented 8 spaces), breaking verbatim `git apply` context! |
| **5. Is dependency expansion sufficient?** | ADCO v1.2.1 uses role-damped PPR (`accel.py` / `intelligence.py`) over all edges, which guarantees `tier2_complete_ratio = 1.0` for selected Tier-3 symbols, **but** does not perform task-aware concept/service-to-model-to-test expansion or distinguish confirmed vs inferred edges with human-readable provenance. |
| **6. Does lexical retrieval miss semantically related code?** | **YES (confirmed in 40-run forensic report)**: On `pydata__xarray-3305` (query mentions `DataArray.quantile`), pure lexical/trigram matching missed `xarray/core/dataset.py` and `xarray/core/variable.py` (`0/2` gold files across all 4 arms). On `sphinx-doc__sphinx-8551` (Python domain `:type:`/`:rtype:` lookup), lexical overlap with `"lookup"` pulled in C-domain `sphinx/domains/c.py` (`SymbolLookupResult`, `LookupKey`) instead of `sphinx/util/docfields.py`. |
| **7. Does graph ranking select irrelevant symbols?** | Yes when high-degree lexical matches (like `sphinx/domains/c.py` or `tests/` files in Django) dominate BM25/PPR without task-intent/domain-concept filtering or redundancy control. |
| **8. Does token accounting cover every rendered component?** | ADCO v1.2.1's `TiktokenTokenizer` accurately counts rendered ADCO blocks/separators/edges, but lacks structured omission reporting (why each omitted candidate was excluded) and patch-readiness budget accounting. |

---

## 3. Target Product Architecture (`src/graphlox/product/`)

Building cleanly on top of `CodeGraph`, `extract_python_repository`, `build_code_graph`, `detect_repository_changes`, and `TiktokenTokenizer`:

1. `src/graphlox/product/task_understanding/` — Deterministic `TaskUnderstandingEngine` → `TaskSpec` (intent, entities, actions, concepts, synonym expansion, repo vocabulary grounding, symbol/file candidates, exclusions, confidence, unresolved ambiguity; optional pluggable LLM adapter interface disabled by default with zero external transmission).
2. `src/graphlox/product/discovery.py` — `HybridCandidateDiscovery` combining BM25, exact symbol match, camelCase/snake_case identifier decomposition, character trigram match, repository vocabulary/concept match, file/module path relevance, and graph degree/relationship signals with per-match evidence and deduplication.
3. `src/graphlox/product/expansion.py` — `TaskAwareDependencyExpander` traversing real `CodeGraph` edges (`IMPORTS`, `CALLS`, `INHERITS`, `REFERENCES`, `CONTAINS`), separating confirmed graph edges from inferred structural links (e.g., matching test files), bounding depth/fanout, and ranking by task relevance.
4. `src/graphlox/product/context_builder.py` — `SourceGroundedContextBuilder` & `PatchReadinessBuilder` extracting exact verbatim source directly from disk/verified spans with 1-based line numbers, exact indentation preserved, file imports, configurable surrounding lines, related symbols, retrieval reason, provenance, SHA-256 freshness validation, and explicit stale/missing-source error reporting (never fabricating line numbers or code).
5. `src/graphlox/product/ranking.py` — `TaskAwareRanker` & `TokenBudgetManager` with documented signal weights, redundancy-aware selection, exact `TiktokenTokenizer` accounting, graceful degradation, and complete omission reporting.
6. `src/graphlox/product/freshness.py` — `SourceFreshnessManager` wrapping `detect_repository_changes()` and `FileExtractionCache` with live file-hash validation, stale-source detection, and manual reconciliation (`reconcile()`).
7. `src/graphlox/product/engine.py` — Unified `TaskAwareRetrievalEngine` orchestrating Phases 2–8 end-to-end with structured failure handling (`A`–`L` diagnostics) and zero mutation of frozen ADCO v1.1/v1.2.1.
