# Retrieval Failure Root-Cause Analysis (Phase 2)

**Target Cases:** `django__django-13512` (`django/contrib/admin/utils.py` missed) and `matplotlib__matplotlib-25479` (`lib/matplotlib/cm.py` and `lib/matplotlib/colors.py` both missed).  
**Pipeline Traced:** `IssueAnalysis` -> `extract_query_terms_and_literals` -> `IncrementalLexicalStore.search_bm25f` -> `V29DebugEngine._rank` (graph expansion + attenuation) -> `BalancedCodingContextPacker.pack` -> `FiveTierContextOrganizer`.  
**Offline Ablation Evidence:** `retrieval_ablation_v32_offline.json`.

---

## 1. Case A: `matplotlib__matplotlib-25479` (Classification: **B — Discovered, Ranked Too Low Due to Unattenuated Non-Prod Noise & Broken `lex_norm`**)

### Exact Pipeline Trace (Frozen `v2.9/v3.1`)
1. **Indexing:** Both gold files (`lib/matplotlib/cm.py`, `lib/matplotlib/colors.py`) ARE indexed in `repo_graph.sqlite` and `hybrid_lexical.sqlite`.
2. **Lexical BM25F (`top_k=300`):**
   - `lib/matplotlib/cm.py` (`lib.matplotlib.cm.register_cmap`): **BM25F rank #8**, raw score `66.54`, `lex_norm = 0.2465`.
   - `lib/matplotlib/colors.py` (`lib.matplotlib.colors.ColorSequenceRegistry`): **BM25F rank #13**, raw score `57.82`, `lex_norm = 0.2142`.
3. **Why both disappeared before context packing (`selected = [_cm.py, galleries/.../colormaps.py, galleries/.../colormap_reference.py, tools/boilerplate.py]`):**
   - **Defect RC-03A:** `v29_debug/engine.py:46-49` (`_NON_PROD_SUPPORT_SEGMENTS`) omitted `/galleries/` and `/tools/`, and did not attenuate `.pyi` type stubs (`axes/_axes.pyi` #7, `cm.pyi` #8). Thus `galleries/users_explain/colors/colormaps.py` (#2), `galleries/examples/color/colormap_reference.py` (#3), and `tools/boilerplate.py` (#4) stole **3 of 4** packing slots at `budget=2600`!
   - **Defect RC-03B:** `galleries/examples/color/colormap_reference.py` achieved `lex_norm = 1.0000` (matching colormap names in the issue repro), which normalized `cm.py`'s `lex_norm` down to **`0.2465 < 0.35`** — below `_rank()`'s graph-seed expansion threshold (`h.lex_norm >= 0.35`), starving `cm.py` of all graph expansion (`graph_score = 0.0000`)!

---

## 2. Case B: `django__django-13512` (Classification: **B + D — Discovered at Raw BM25F Rank #48, Dropped by Node `top_k=80` Cutoff + Package Re-Export Graph Gap**)

### Exact Pipeline Trace (Frozen `v2.9/v3.1`)
1. **Indexing:** Both gold files (`django/contrib/admin/utils.py`, `django/forms/fields.py`) ARE indexed (`2,714` files in `repo_graph.sqlite`).
2. **Lexical BM25F (`top_k=300`):**
   - `django/forms/fields.py`: **BM25F rank #3** (`score=20.49`, `lex_norm=0.7259`) -> packed cleanly.
   - `django/contrib/admin/utils.py` (`display_for_field`): **BM25F file rank #48** (`score=11.48`, `lex_norm=0.4066`, matching `['admin', 'display', 'django', 'field', 'json', 'jsonfield']`) -> **`NOT_IN_RANKED`**!
3. **Why `django/contrib/admin/utils.py` disappeared:**
   - **Defect RC-04A (Query noise):** Top query terms were polluted by GitHub URL & issue metadata (`zhaoqi99: 1.6`, `zhao: 1.6`, `qi99: 1.6`, `file_cands=('github.com/adamchainz/django-mysql/pull/714.And',)`), while title terms `admin` and `display` had lower weight (`1.0`).
   - **Defect RC-04B (Node-level `top_k=80` cutoff):** `search_bm25f(..., top_k=80)` counts **symbol nodes**, not distinct files. Multi-symbol matches in `json.py`, `jsonb.py`, and `test_jsonfield.py` consumed the 80-node cap before file rank #48 (`admin/utils.py::display_for_field`) could enter `_rank()`.
   - **Defect RC-04C (Package re-export graph gap):** Direct SQLite inspection of `repo_graph.sqlite` confirmed `admin/utils.py` has `434` graph edges, but **`0` edges** linking it to `django/db/models/fields/json.py` or `django/forms/fields.py` because it accesses `models.JSONField` through the `django.db.models` package re-export.

---

## 3. Offline Verification of Isolated `V32RetrievalRefiner` (`budget = 2600`, Zero API Calls)

| Split / Task | Frozen `v2.9/v3.1` Recall | `V32RetrievalRefiner` Recall | Gold File Rank Lift (`V32RetrievalRefiner`) |
|---|---:|---:|---|
| **Dev Mean (`5` tasks)** | **100.0%** | **100.0%** (0 regressions!) | All 9/9 Dev gold files ranked #1–#3 |
| `astropy__astropy-8707` (Val) | 0.50 | 0.50 | `header.py` #3, `card.py` **#5** |
| `django__django-13512` (Val) | 0.50 | 0.50 | `forms/fields.py` #4, `admin/utils.py` **`NOT_IN_RANKED` -> #26** |
| `matplotlib__matplotlib-25479` (Val) | 0.00 | 0.00 | `cm.py` **#8 -> #4**, `colors.py` **#12 -> #6** (gallery/tool theft eliminated!) |
| `psf__requests-1766` (Val) | 1.00 | 1.00 | `requests/auth.py` #1 |
| `pydata__xarray-3095` (Val) | 0.50 | 0.50 | `variable.py` #2, `indexing.py` #39 |
| **Val Mean (`5` tasks)** | 50.0% | 50.0% | Honest negative on 2600 packing cutoff: `cm.py` (#4) & `card.py` (#5) now sit right at the 4-file packing boundary. |

**Honest conclusion:** `V32RetrievalRefiner` eliminated 100% of gallery/tool slot theft and dramatically improved gold ranks (`#8/#12 -> #4/#6` on `matplotlib-25479`; `NOT_IN_RANKED -> #26` on `django-13512`) with zero Dev regression, while showing that **tight 2600-token packing (3–4 files max)** and **package re-export graph resolution** remain the next structural retrieval frontiers.
