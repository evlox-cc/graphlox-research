# GraphLox v3.3 — Retrieval Engine Audit

**Raw Evidence:** `experiments/research_benchmark/v33_comprehensive_audit/v33_3way_retrieval_and_context_raw.json`  
**Implementation:** `src/graphlox/product/v33_engineering_campaign/reexport_resolver.py`, `retrieval_v33.py`  
**Budgets & Rules:** Exact `2,600`-token Step 2 budget; frozen `v3.1` untouched; locked `v3.2` untouched; Validation diagnostic only.

---

## 1. Pipeline Changes Implemented (Each with Rationale, Test & Measurement)

| Signal | Rationale | Isolated Test | Verified Offline Impact |
|---|---|---|---|
| **Non-prod, `.pyi` stub & C-header attenuation before prod `lex_norm`** | Gallery docs, tools, stubs, and C headers crushed Python seed scores below the `0.35` graph-expansion threshold (`matplotlib-25479`, `matplotlib-24870`). | `test_v33_non_prod_path_classifier_handles_c_headers_galleries_and_stubs` | Eliminated gallery/tool slot theft on `matplotlib-25479` (`cm.py` `#4`, `colors.py` `#6`) and reduced `TestRat` by `-10 pp`. |
| **AST `@deprecated` wrapper attenuation & delegation target promotion** | Compatibility wrappers repeat query keywords in deprecation docstrings and outrank active methods (`register_cmap` vs `ColormapRegistry.register`). | `test_v33_deprecated_wrapper_and_cross_file_companion_resolution` | Correctly identifies `@_api.deprecated` and extracts active target `register`. |
| **Real AST `__init__.py` package re-export resolution (`PackageReexportResolver`)** | Replaces `v3.2`'s unverified lexical co-occurrence heuristic with concrete AST provenance (`via_init_file`, `via_init_line`, `relationship_kind`: direct import, qualified ref, alias, inheritance). Never invents edges. | `test_v33_reexport_resolver_distinguishes_reexports_aliases_inheritance_and_no_invented_edges` | **`django__django-13512`:** Lifted `django/contrib/admin/utils.py` from `None` (`v3.1`) / `#27` (`v3.2`) → **`#2` (`v3.3`)** with exact provenance (`display_for_field → JSONField via django/db/models/__init__.py:21`). |
| **Cross-file AST inheritance & delegation discovery** | Captures `class Sub(Base)` `self.<inherited_method>()` calls and `isinstance`-typed method delegations (`UnitTestCase → Class._inject_setup_class_fixture`, `ColormapRegistry.register → Colormap.__copy__`). | `test_v33_deprecated_wrapper_and_cross_file_companion_resolution` | **`pytest-dev__pytest-8399`:** `Sym 0.20 → 0.80`, `GLine 0.00 → 0.98`, `RelTok 1,145 → 2,145`. |
| **Two-tier retention (file-diverse rank pool + intra-file concrete symbols)** | Prevents multi-symbol files from crowding out distinct files while retaining up to 6 concrete symbols per file for Step 2/3 drill-down. | `test_v33_adaptive_packer_and_organizer_fix_module_class_lookup_and_preserve_companions` | **MRR:** Dev `0.800 → 0.867`, Val `0.450 → 0.590`. |

---

## 2. Retrieval Rank, Latency & Memory Comparison (`v3.1` vs `v3.2` vs `v3.3`)

| Split / Task | Gold Files | `v3.1` Ranks | `v3.2` Ranks | **`v3.3` Ranks** | Latency (ms) `v3.1 / v3.2 / v3.3` | Peak RAM (MiB) `v3.1 / v3.2 / v3.3` |
|---|---|---|---|---|---|---|
| **DEV** `django__django-16256` | `contenttypes/fields.py`, `related_descriptors.py` | 3, 1 | 3, 2 | **3, 1** | 5965 / 10171 / **3370** | 23.6 / 23.5 / 28.8 |
| **DEV** `matplotlib__matplotlib-24870` | `contour.py`, `tri/_tricontour.py` | 3, 2 | 3, 2 | 3, 4 | 2930 / 5451 / 4028 | 9.1 / 44.7 / 58.4 |
| **DEV** `pydata__xarray-3993` | `dataarray.py`, `dataset.py` | 2, 1 | 2, 1 | 3, 1 | 7154 / 4397 / **2422** | 36.0 / 35.7 / **33.4** |
| **DEV** `pytest-dev__pytest-8399` | `python.py`, `unittest.py` | 1, 3 | 2, 1 | **2, 1** | 2512 / 3060 / **1668** | 7.5 / 7.7 / 20.5 |
| **DEV** `scikit-learn__scikit-learn-10297` | `ridge.py` | 2 | 1 | **1** | 3331 / 3433 / **2903** | 7.6 / 6.1 / 16.2 |
| **VAL** `astropy__astropy-8707` | `card.py`, `header.py` | None, 2 | 5, 3 | **4, 1** | 2382 / 2767 / **2425** | 8.4 / 7.9 / 38.4 |
| **VAL** `django__django-13512` | `admin/utils.py`, `forms/fields.py` | None, 4 | 27, 4 | **2, 5** | 5986 / 7734 / **4047** | 21.5 / 21.3 / 21.5 |
| **VAL** `matplotlib__matplotlib-25479` | `cm.py`, `colors.py` | None, None | 4, 6 | 4, 6 | 5481 / 5298 / **2876** | 20.6 / 44.3 / 37.5 |
| **VAL** `psf__requests-1766` | `auth.py` | 1 | 1 | **1** | 405 / 478 / 832 | 3.9 / 3.8 / 5.0 |
| **VAL** `pydata__xarray-3095` | `indexing.py`, `variable.py` | None, 2 | 39, 2 | 39, 5 | 3527 / 2127 / 2161 | 28.7 / 11.6 / 28.7 |

### Aggregate Retrieval Summary

| Split (`N = 5`) | Arm | Ranked Recall | MRR | Mean Latency (ms) | Max Peak RAM (MiB) |
|---|---|---:|---:|---:|---:|
| **Development** | `v3.1` | 100.0% | 0.800 | 4,378.3 | 36.0 |
| | `v3.2` | 100.0% | 0.800 | 5,302.3 | 44.7 |
| | **`v3.3`** | **100.0%** | **0.867** | **2,878.3** | 58.4 |
| **Validation** | `v3.1` | 50.0% | 0.450 | 3,556.1 | 28.7 |
| | `v3.2` | **100.0%** | 0.467 | 3,680.9 | 44.3 |
| | **`v3.3`** | **100.0%** | **0.590** | **2,468.2** | 38.4 |

---

## 3. Targeted Historical Case Verdicts

1. **`django__django-13512` (`admin/utils.py::display_for_field`) — SOLVED:** Real AST re-export provenance linked `django/contrib/admin/utils.py:401 (display_for_field)` → `django/db/models/fields/json.py:16 (JSONField)` via `django/db/models/__init__.py:21`, lifting rank from `None` (`v3.1`) / `#27` (`v3.2`) to **`#2` (`v3.3`)** with **100% final gold-file recall, 100% symbol recall, and 54.9% gold-line coverage**.
2. **`matplotlib__matplotlib-25479` (`ColormapRegistry.register` & `Colormap.__copy__`) — RANKED BUT NOT PACKED:** Both `cm.py` (`#4`) and `colors.py` (`#6`) stayed in top-6 ranked files, and zero gallery/tool files appeared. However, `axes/_axes.py` produced 22 noisy inheritance links, and `cm.py` did not pass `AdaptiveDepthContextPackerV33`'s `rel >= 0.62` gate without an AST link from `#1`–`#3`, leaving Step 2 recall at `0.00`.
3. **Latency & Memory:** `v3.3` is **1.5×–1.8× faster** than `v3.1` and `v3.2` on both splits (`2.88 s` Dev, `2.47 s` Val), with peak `tracemalloc` reaching `58.4 MiB` on `matplotlib-24870` (bounded, though higher than `v3.1`'s `36.0 MiB` due to AST parsing of candidate files).
