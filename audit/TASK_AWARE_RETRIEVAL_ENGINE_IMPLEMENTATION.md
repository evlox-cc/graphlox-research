# GraphLox — Task-Aware Retrieval Engine Implementation Report (`v2.0.0-task-aware`)

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Engine Version**: `2.0.0-task-aware` (`src/graphlox/product/`)  
**Test Suite Result**: **`184 / 184 PASSED`** (`20s`, `0` failures)  
**Protected Checksums**: **`11 / 11` EXACT MATCH** (zero frozen research modifications)

---

## 1. Original Architecture

GraphLox's core indexing & research pipeline consists of:
- Repository scanner & AST parser (`src/graphlox/ingestion/`, `src/graphlox/parsing/`), building `CodeGraph` (`SourceFile`, `Symbol`, `SymbolSpan`, `Relationship`).
- Incremental change detection via SHA-256 hashes (`src/graphlox/ingestion/incremental.py`).
- Frozen research retrieval algorithms: ADCO v1.1 (`src/graphlox/optimization/`, `src/graphlox/intelligence/`) and ADCO v1.2.1 (`src/graphlox/adco_v121/`), evaluated under Spec 37 (`src/graphlox/live_eval/`).

---

## 2. Root Causes Addressed (From 40-Run Qwen Forensic Analysis)

| Forensic RC | Root Cause | How `src/graphlox/product/` Addresses It |
|---|---|---|
| **RC-01** | Delivered context omitted per-line numbers, surrounding lines, verbatim imports, and stripped leading indentation on Tier-3 first lines | `SourceGroundedContextBuilder` reads verbatim disk lines with exact 1-based line numbers (`42 \| ...`), preserved leading indentation on EVERY line, configurable `surrounding_lines`, and verbatim AST-extracted file imports. |
| **RC-04 / RC-05** | Pure lexical retrieval missed conceptually linked implementation files (`0/2` gold files on `pydata__xarray-3305` across all 4 frozen arms) | `TaskUnderstandingEngine` + `HybridCandidateDiscovery` + `TaskAwareDependencyExpander` combine identifier decomposition, domain concept expansion, IDF-weighted BM25, trigrams, file-path signals, and real `CodeGraph` edge traversal. |
| **RC-06** | Context lacked grounding provenance and freshness verification | Every `SourceGroundedBlock` carries live disk SHA-256 verification (`disk_verified` vs `stale_index` / `missing_source` / `missing_span`) and explicit `retrieval_reason` + `dependency_evidence`; never fabricates unavailable source. |

---

## 3. New Components Created

All new capabilities live strictly under `src/graphlox/product/` (zero imports from frozen ADCO v1.1/v1.2.1 back into `product/`):

1. `src/graphlox/product/task_understanding/models.py` — `TaskIntent`, `TaskConcept`, `TaskSpec`, `OptionalLLMInterpreter`.
2. `src/graphlox/product/task_understanding/engine.py` — Deterministic `TaskUnderstandingEngine` (no paid API required; explicit `allow_external_transmission=True` guard if an optional LLM adapter is supplied) and `split_identifier()`.
3. `src/graphlox/product/task_understanding/__init__.py` — Package exports.
4. `src/graphlox/product/discovery.py` — `HybridCandidateDiscovery` (`DISCOVERY_WEIGHTS`: `exact_symbol=0.30`, `bm25=0.25`, `concept_vocab=0.18`, `file_path=0.12`, `trigram=0.10`, `graph_signal=0.05`; skips noisy standalone `IMPORT`/`MODULE` nodes; tracks per-channel evidence).
5. `src/graphlox/product/expansion.py` — `TaskAwareDependencyExpander` (bounded multi-hop traversal over real `CodeGraph` edges `CALLS`, `INHERITS`, `IMPORTS`, `TESTS`, `CONTAINS`; separates `confirmed_graph_edge` from `inferred_test_link`).
6. `src/graphlox/product/context_builder.py` — `SourceGroundedContextBuilder`, `SourceGroundedBlock`, `PatchReadinessContext` (exact verbatim disk extraction, preserved indentation, 1-based line numbers, file imports, surrounding lines, SHA-256 freshness).
7. `src/graphlox/product/ranking.py` — `TaskAwareRanker`, `TokenBudgetManager` (bidirectional span-overlap deduplication, minimum-relevance cutoff, exact `TiktokenTokenizer` budget enforcement, graceful `summary_only` degradation, complete `OmittedCandidate` reporting).
8. `src/graphlox/product/freshness.py` — `SourceFreshnessManager`, `FreshnessReport` (wraps existing `detect_repository_changes()` & `incremental_update_graph()` without a second redundant index).
9. `src/graphlox/product/engine.py` — `TaskAwareRetrievalEngine`, `TaskAwareRetrievalResult`, `DiagnosticCategory` (failure categories A–L), `RetrievalDiagnostic`.
10. `src/graphlox/product/__init__.py` — Public product API exports.
11. `tests/unit/product/test_task_aware_engine.py` — 11 unit, integration, freshness, token-budget, and frozen-research regression tests.
12. `audit/TASK_AWARE_ENGINE_AUDIT.md`, `audit/task_aware_offline_eval_results.json`, `audit/TASK_AWARE_RETRIEVAL_ENGINE_IMPLEMENTATION.md` — Audit & evaluation artifacts.

---

## 4. Existing Components Reused / Modified

- **Existing Components Reused (Read-Only)**: `CodeGraph`, `Symbol`, `SymbolSpan`, `SourceFile`, `RelationshipType`, `extract_python_repository`, `build_code_graph`, `detect_repository_changes`, `incremental_update_graph`, `FileExtractionCache`, `TiktokenTokenizer`.
- **Existing Source Files Modified**: **None** (`0` existing `src/graphlox/` files were modified for this upgrade).

---

## 5. Frozen Files Preserved (11 / 11 Verified Unchanged)

- `research/15_adco_v1_1_specification.md`
- `research/28_adco_v1_2_1_specification.md`
- `research/37_phase_4_preregistered_experiment_protocol.md`
- `research/datasets/phase_4_dataset_manifest.json`
- `research/phase4_execution/swebench_test_patches.json`
- `src/graphlox/intelligence/ppr.py`
- `src/graphlox/optimization/engine.py`
- `src/graphlox/optimization/objective.py`
- `src/graphlox/adco_v121/models.py`
- Django `tasks.json` & `evaluation_labels.json`

Verified via automated regression test `test_frozen_research_isolation_and_checksums` (`ZERO` imports of `graphlox.product` in `adco_v121/`, `optimization/`, `intelligence/`, or `live_eval/`).

---

## 6. Retrieval Pipeline Explanation

```text
Natural-Language Request
  -> SourceFreshnessManager.check_freshness()     [SHA-256 live disk check; optional reconcile()]
  -> TaskUnderstandingEngine.understand()         [TaskSpec: intent, entities, actions, concepts, uncertainty]
  -> HybridCandidateDiscovery.discover()          [6-channel IDF-weighted lexical + concept + path + graph]
  -> TaskAwareDependencyExpander.expand()         [Bounded real CodeGraph edge traversal + test links]
  -> TaskAwareRanker.rank()                       [Merged score + human-readable explanation]
  -> TokenBudgetManager.allocate()                [Span dedup + SourceGroundedContextBuilder + exact Tiktoken budget]
  -> PatchReadinessContext + Diagnostics (A–L)    [Targets, dependencies, tests, omissions, confidence]
```

---

## 7. Task Understanding & Source Context Examples

### Example Task Understanding (`"I need to implement a refund system."`)
- **Intent**: `implement_feature`
- **Explicit / Inferred Concepts**: `payment`, `transaction`, `order`, `payment_status`, `payment_gateway`, `reversal`, `error_handling`, `authorization`, `test`
- **Inferred Actions**: `create_refund`, `validate_refund`, `process_refund`, `update_transaction`, `update_order_state`
- **Uncertainty Note (when `refund` not yet in repo)**: `"Explicit terms not found directly in indexed repository vocabulary: refund"`

### Example Source-Grounded Block Format
```text
FILE: payments/payment_service.py
SYMBOL: payments.payment_service.PaymentService.process_payment
TYPE: method
LINES: 10-14 (context lines: 8-14)
PROVENANCE: disk_verified | KIND: verbatim_source | FRESH: True
FILE_SHA256: <sha256>
IMPORTS:
  from orders.order_service import OrderService
  from payments.payment_gateway import PaymentGateway
  from payments.payment_model import Transaction
SOURCE:
   8 |         self.orders = orders
   9 |
  10 |     def process_payment(self, order_id: str, amount_cents: int, token: str) -> Transaction:
  11 |         txn_id = self.gateway.charge(amount_cents, token)
...
RETRIEVAL REASON:
  BM25 lexical relevance (...); Matched task concepts: order, payment, transaction
```

---

## 8. Offline Evaluation Results (Zero LLM API Calls, 4,000-Token Budget)

Raw data: `audit/task_aware_offline_eval_results.json`

### A. Development Set (5 Qwen Forensic Tasks — Side-by-Side vs Recorded 4K Frozen Arms)

| System / Arm (@ 4,000 Tokens) | Mean Gold File Recall | Mean Symbol-in-Ctx Recall | `pydata__xarray-3305` Gold File Recall | Exact Disk Line Accuracy | Provenance Complete |
|---|---:|---:|---:|---:|---|
| `bm25_flat` *(frozen ref)* | `36.7%` | `50.0%` | `0.0%` | N/A *(no per-line numbers)* | No |
| `aider_repomap_style` *(frozen ref)* | `36.7%` | `52.5%` | `0.0%` | N/A *(no per-line numbers)* | No |
| `adco_v1_1` *(frozen ref)* | `46.7%` | `45.8%` | `0.0%` | N/A *(header only, dedented L1)* | No |
| `adco_v1_2_1` *(frozen ref)* | `46.7%` | `41.7%` | `0.0%` | N/A *(header only, dedented L1)* | No |
| **`TaskAwareRetrievalEngine` (`v2.0.0`)** | **`50.0%`** | **`50.0%`** | **`50.0%`** | **`100.0%`** | **Yes (`100%`)** |

*Dev per-task breakdown (`v2.0.0`)*: `django-16256` (`F_R=50%`, `F1=50%`), `sphinx-8551` (`F_R=50%`, `F1=22.2%`), `sympy-19783` (`F_R=100%`, `F1=57.1%`), `xarray-3305` (`F_R=50%`, `F1=50%`), `pylint-8898` (`F_R=0%` — missed because issue names CLI flag `bad-names-rgxs` without naming `argument.py`). Mean File Precision: `30.9%`, Mean File F1: `35.9%`, Mean Tokens: `3,844 / 4,000`, Mean Retrieval Latency: `3,979.2 ms`.

### B. Separate Held-Out Set (5 Unseen Stage 1 Tasks — Zero Tuning)

| Task ID | File Precision | File Recall | File F1 | Symbol-in-Ctx Recall | Tokens Used | Exact Line Accuracy | Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matplotlib__matplotlib-24870` | `0.0%` | `0.0%` | `0.0%` | `0.0%` | `3,881` | `100.0%` | `2,195.5` |
| `psf__requests-1724` | `0.0%` | `0.0%` | `0.0%` | `100.0%` | `3,862` | `100.0%` | `330.6` |
| `pytest-dev__pytest-10081` | `16.7%` | `100.0%` | `28.6%` | `0.0%` | `3,927` | `100.0%` | `923.7` |
| `scikit-learn__scikit-learn-25102` | `0.0%` | `0.0%` | `0.0%` | `66.7%` | `3,860` | `100.0%` | `2,528.1` |
| `astropy__astropy-13398` | `50.0%` | `50.0%` | `50.0%` | `0.0%` | `3,773` | `100.0%` | `3,248.6` |
| **Mean (Held-Out 5)** | **`13.3%`** | **`30.0%`** | **`15.7%`** | **`33.3%`** | **`3,861`** | **`100.0%`** | **`1,845.3`** |

---

## 9. Test Results & Exact Commands

- **Full Offline Suite**:
  ```bash
  cd /Users/asifrec/Desktop/graphlox && .venv/bin/pytest tests/unit/ -q --tb=short
  ```
  Result: **`184 / 184 PASSED`** (`20s`, `0` failures).
- **Run the New Engine Programmatically**:
  ```bash
  cd /Users/asifrec/Desktop/graphlox && .venv/bin/python -c '
  from graphlox.product import TaskAwareRetrievalEngine
  eng = TaskAwareRetrievalEngine.from_repository("/path/to/repo")
  res = eng.retrieve("I need to implement a refund system.", token_budget=4000)
  print(res.rendered_context)
  '
  ```

---

## 10. Known Limitations & Remaining Work

1. **String-Literal / CLI-Flag Discovery Gap**: On tasks where the bug report references a CLI flag or string constant (`bad-names-rgxs` in `pylint-8898`, `contour` boolean-array behavior in `matplotlib-24870`), symbol-name + signature indexing alone can miss files where the flag appears only inside function body string literals. Indexing body string literals / docstrings in a future iteration of `HybridCandidateDiscovery` would address this.
2. **Cold Retrieval Latency (`1.8s–4.0s`)**: `HybridCandidateDiscovery` currently builds its token/IDF document table per query; caching the inverted index keyed by `CodeGraph` fingerprint (mirroring `accel.py`) would drop warm queries below `100 ms`.
3. **Downstream Patch-Application Evaluation**: Offline retrieval metrics confirm `100%` exact line-number and verbatim-indentation accuracy, but actual downstream patch-apply / SWE-bench test pass rate improvement can only be measured in a separately approved live experiment.
