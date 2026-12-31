# GraphLox v3.1 — Context Ordering Experiment (Phase 4)

**Campaign:** `v31_model_context_campaign`  
**Isolated Candidate:** `src/graphlox/product/v31_context_investigation/context_organizer.py` (`FiveTierContextOrganizer`)  
**Controlled Comparison:** Frozen `v3.0` (`num_ctx=4096`, append-at-end ordering, `0.72/0.28` split) vs `v31_ordering` (`num_ctx=4096`, strict 5-tier ordering + anti-dilution, identical `v3.0` single-file planner and `qwen2.5-coder:7b` model).

---

## 1. Design of the 5-Tier Context Ordering Candidate

To isolate context ordering from context-window size and multi-file planning, `v31_ordering` kept `num_ctx=4096`, `exploration_token_budget=2000`, `max_revisions=2`, `implement_max_tokens=1024`, and the exact frozen `ImplementationPlanner`, changing **only** how retrieved source context is preserved and ordered:

1. **Anti-dilution exploration (`preserve_primary_budget=True`):** Primary `V29DebugEngine.context()` receives **100% of `exploration_token_budget`** (eliminating the `0.72` cap that dropped `contour.py` and `python.py`). Secondary query results may only displace Tier 5 noise (docs/galleries/examples/vendored headers) and never evict Tier 3 implementation code.
2. **Strict 5-Tier Source Hierarchy:**
   - **Tier 1 (`[TIER 1]`):** Complete target functions / methods FIRST at token offset `0` (for large classes like `RidgeClassifierCV`, extracts `__init__` + immediate method, skipping 80-line docstrings that caused docstring-edit traps in `v3.0`).
   - **Tier 2 (`[TIER 2]`):** Relevant enclosing class definition header and top-of-file module imports NEXT.
   - **Tier 3 (`[TIER 3]`):** Related implementation dependencies & callers NEXT (deduplicated against Tier 1).
   - **Tier 4 (`[TIER 4]`):** Related test files NEXT (`tests/`, `testing/`, `test_*.py`).
   - **Tier 5 (`[TIER 5]`):** Secondary documentation, galleries, examples, and C/C++ headers LAST (`docs/`, `galleries/`, `plot_types/`, `extern/`).
3. **Clean verbatim rendering:** Replaces per-line `123 | ` prefixes with range headers (`FILE: path (lines S-E)`) in Tier 1–5 blocks to eliminate line-number copying into `<<<SEARCH`.

---

## 2. Controlled Development Results (`v31_ordering_dev5` vs Frozen `v30_dev5`, Both at `num_ctx=4096`)

| Metric | Frozen `v3.0` (`4096`) | `v31_ordering` (`4096`) | Delta |
|---|---:|---:|---:|
| **Exploration File Recall** | 70.0% | **90.0%** | **+20.0 pp** |
| Plan Gold-File Recall | 60.0% | 60.0% | 0.0 pp |
| Valid & Applied Patches | 2 / 5 (40%) | 2 / 5 (40%) | 0.0 pp |
| Existing Base-Repo Tests Passed | **2 / 5 (40%)** | 1 / 5 (20%) | -20.0 pp |
| Official Docker Executed | 2 / 5 (40%) | 2 / 5 (40%) | 0.0 pp |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0.0 pp** |
| Mean Prompt / Completion Tokens | 7,208 / 1,526 | 7,524 / 1,860 | +4.4% / +21.9% |
| Mean Wall Latency | 386.3 s | 434.0 s | +47.7 s (+12.3%) |
| Ollama Loaded Memory | 5.1 GB | 5.1 GB (`peak RSS 5,796.4 MB`) | 0.0 GB |

---

## 3. Per-Task Evidence: Did Ordering Actually Deliver Better Code?

| Task ID | `v3.0` -> `v31_ordering` File Recall | Tier 1 Target Block Delivered at Offset 0 | What `qwen2.5-coder:7b` Did |
|---|---:|---|---|
| `django__django-16256` | 0.50 -> 0.50 | `related_descriptors.py` (`1,096` tok at offset 0) | Emitted `SEARCH == REPLACE` no-op on Attempts 0, 1, and 2. |
| `matplotlib__matplotlib-24870` | **0.50 -> 1.00** | `_tricontour.py` (`360` tok at offset 0); `src/tri/_tri.h` demoted to Tier 5 (`732` tok) | Emitted a much cleaner patch (`if self.levels is None: self.levels = [0.5]`), passed 65/65 existing tests, failed `test_bool_autolevel` because `contour.py` was not edited (single-file plan). |
| `pydata__xarray-3993` | 1.00 -> 1.00 | **Both** `dataset.py` and `dataarray.py` `integrate` bodies (`1,067` tok at offset 0) | Att 0: no-op; Att 1: hallucinated docstring; Att 2: truncated markdown fence. |
| `pytest-dev__pytest-8399` | **0.50 -> 1.00** | `_pytest/unittest.py` (`240` tok at offset 0); `python.py` restored in Tier 3 | Zero line-number echoing! Att 0 anchor miss, Att 1 truncated at `1024`, Att 2 no-op. |
| `scikit-learn__scikit-learn-10297` | 1.00 -> 1.00 | `RidgeClassifierCV.__init__` + `fit` (`423` tok at offset 0, docstring skipped!) | Att 0 truncated at `1024`; Att 1 inserted closing `"""` + duplicate `def __init__` inside docstring L1249 (`SyntaxError` L1404); Att 2 overwrote `_BaseRidgeCV.fit` L1128–1155 with `def __init__` (`SyntaxError` L1184). |

---

## 4. Honest Assessment of Phase 4

1. **What improved:** Anti-dilution + 5-tier ordering cleanly achieved its engineering goals — Dev-5 gold-file recall jumped **+20.0 pp (`70% -> 90%`)**, C++ headers and tests were properly demoted below target functions, line-number prefix echoing dropped to `0 / 5`, and `matplotlib__matplotlib-24870` produced a cleaner `_tricontour.py` edit.
2. **What did NOT improve:** End-to-end coding performance on `qwen2.5-coder:7b` **did not improve** (`applied=2/5`, `exPass` dropped from `2/5` to `1/5`, `official F2P=0/5`). The `scikit-learn__scikit-learn-10297` regression is especially telling: when `v3.0` left the docstring at position 0, Qwen harmlessly duplicated docstring text (passing existing tests by doing nothing); when `v3.1` placed `__init__` at position 0, Qwen attempted to actually implement `store_cv_values` in `__init__` and corrupted Python syntax on two consecutive attempts.
3. **Implication:** Context ordering fixes context visibility, **not** 7B model code-editing fidelity.
