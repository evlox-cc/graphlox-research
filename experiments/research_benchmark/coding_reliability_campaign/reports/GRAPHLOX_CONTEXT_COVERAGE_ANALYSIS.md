# GraphLox — Exact Context Coverage Analysis (File Recall vs Gold-Symbol Line Coverage)

**Date**: 2026-12-28 | **Raw Data**: `forensics/forensic_30_runs.json`, `forensics/dev10_context_coverage_comparison.json`

---

## 1. Key Discovery: File Recall Can Be Deeply Misleading Without Source-Line Coverage

A coding agent cannot write a valid patch from a file path or a docstring alone — it needs the **exact verbatim source lines of the functions/methods being edited**. Measuring exact Python AST span overlap between `expected_symbols_evaluation_only` and the line numbers actually delivered in `rendered_context` exposed the hidden defect in frozen `v2.8`:

### Baseline Comparison on Dev 10 (`2,000`-Token Budget)

| System | Mean File Recall | **Mean Gold-Symbol Source-Line Coverage** | Irrelevant Context Char Ratio |
|---|---:|---:|---:|
| `A_bm25_baseline` | 23.3% | **12.5%** | 67.6% |
| `C_graphlox_v27` | 30.8% | 6.6% | 73.8% |
| `D_graphlox_v28` (Frozen) | **45.8%** | **8.6%** *(LOWER than BM25!)* | 64.1% |
| **`E_coding_reliability` (`v28-coding-reliability-candidate-01`)** | **45.8%** | **15.1% (`1.76×` vs v2.8!)** | **53.9% (`-10.2 pp`!)** |

### Budget = 4,000 Tokens (Dev 10)

| System | Mean File Recall | **Mean Gold-Symbol Source-Line Coverage** | Irrelevant Context Char Ratio |
|---|---:|---:|---:|
| `D_graphlox_v28` (Frozen) | 60.8% | 17.9% | 69.2% |
| **`E_coding_reliability` (`v28-coding-reliability-candidate-01`)** | **60.8%** | **27.1% (`1.51×` vs v2.8!)** | **57.9% (`-11.3 pp`!)** |

---

## 2. Per-Task Context Coverage Before vs After (`v28` -> `v28-coding-reliability-candidate-01`)

### At 2,000 Tokens

| Task ID | File Recall (`v28 -> CR`) | Gold-Symbol Line Cov (`v28 -> CR`) | Irrelevant Ratio (`v28 -> CR`) | Forensic Explanation |
|---|---|---|---|---|
| `astropy__astropy-13398` | 0.25 -> 0.25 | 0.00 -> 0.00 | 0.82 -> **0.72** | At 4K, drill-down lifts line coverage `0.00 -> 0.38`! |
| `django__django-16256` | 0.50 -> 0.50 | 0.29 -> 0.28 | 0.40 -> **0.37** | Delivers `related_descriptors.py` M2M methods cleanly |
| `matplotlib__matplotlib-24870` | 1.00 -> 0.50 | **0.00 -> 0.14** | 0.40 -> 0.66 | Drill-down delivers real `contour.py` methods instead of tail stub |
| `mwaskom__seaborn-3187` | **0.00 -> 0.50** | 0.00 -> 0.00 | 1.00 -> **0.69** | `RC-CODE-01A` fixed `"example"` bug; eliminated `examples/` flood |
| `psf__requests-1921` | 0.00 -> 0.00 | 0.00 -> 0.00 | 1.00 -> 1.00 | Retrieval miss (`sessions.py` not triggered lexically) |
| `pydata__xarray-3993` | 1.00 -> 1.00 | **0.20 -> 0.32** | 0.17 -> **0.00** | **0% irrelevant code**; expanded into `integrate` body |
| `pylint-dev__pylint-4551` | 0.00 -> 0.00 | 0.00 -> 0.00 | 1.00 -> 1.00 | Retrieval miss on 4 `pyreverse/` files |
| `pytest-dev__pytest-8399` | 0.50 -> 0.50 | 0.00 -> 0.00 | 0.47 -> 0.51 | Target `cleanup` is 2-line inner helper inside `unittest.py` |
| `scikit-learn__scikit-learn-10297` | 1.00 -> 1.00 | **0.18 -> 0.46** | 0.62 -> **0.16** | AST class drill-down reached `RidgeClassifierCV.__init__` past 95L docstring! |
| `sphinx-doc__sphinx-10673` | 0.33 -> 0.33 | **0.18 -> 0.31** | 0.53 -> **0.27** | Complete `TocTree.resolve` / `_entries_from_toctree` lines delivered |

### At 4,000 Tokens (Selected Highlights)
- `astropy__astropy-13398`: `GoldSymLineCov` **`0.00 -> 0.38`**, `Irrel` **`0.86 -> 0.54`**
- `matplotlib__matplotlib-24870`: `GoldSymLineCov` **`0.00 -> 0.19`**
- `pydata__xarray-3993`: `GoldSymLineCov` **`0.34 -> 0.51`**, `Irrel` **`0.48 -> 0.36`**
- `scikit-learn__scikit-learn-10297`: `GoldSymLineCov` **`0.18 -> 0.46`**, `Irrel` **`0.81 -> 0.57`**
- `sphinx-doc__sphinx-10673`: `GoldSymLineCov` **`0.33 -> 0.48`**, `Irrel` **`0.58 -> 0.45`**
- *(Honest regression noted)*: On `django__django-16256` at `4,000` tokens only, `GoldSymLineCov` moved `0.93 -> 0.68` because larger per-file cap (`0.48`) gave slightly more lines to file #1 (`related_descriptors.py`) before packing all 3 methods of file #2 (`contenttypes/fields.py`). Overall mean across all 10 tasks rose **`+9.2 pp`** (`17.9% -> 27.1%`) with **`-11.3 pp`** less irrelevant noise.
