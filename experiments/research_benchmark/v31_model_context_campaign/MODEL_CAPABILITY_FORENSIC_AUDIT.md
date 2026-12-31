# GraphLox v3.1 — Model Capability Forensic Audit (`qwen2.5-coder:7b`)

**Campaign:** `v31_model_context_campaign`  
**Date:** 2026-12-28  
**Model Under Audit:** `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`, 7.6B params, native context `32,768`, Ollama `0.40.26`, CPU-only Intel i9-9900K / 16 GB RAM)  
**Scope:** Complete forensic inspection of all 10 Frozen `v3.0` Development (`5`) and Validation (`5`) task runs (`44` total LLM calls), raw prompts, delivered source blocks, and raw model responses. Held-Out (`40` tasks) strictly untouched.

---

## 1. Executive Findings

A line-by-line forensic inspection of every prompt, source block, and raw response across all 10 `v3.0` runs proves that **zero calls exceeded `num_ctx=4096`** and that **both context-assembly defects and severe 7B quantized model capability limits co-occurred**:

1. **No-op edit collapse (`SEARCH == REPLACE`):** Occurred across **5 / 10 tasks** (`django__django-16256`, `pydata__xarray-3993`, `matplotlib__matplotlib-25479`, `pydata__xarray-3095`, and later `pytest-dev__pytest-8399` in `v3.1`). Even when given exact verbatim target functions at offset `0` and explicit instructions forbidding no-op edits, `qwen2.5-coder:7b` repeatedly copied `SEARCH` identically into `REPLACE`.
2. **Output truncation (`implement_max_tokens=1024`, NOT `num_ctx=4096`):** Occurred on **4 / 10 tasks** (`pytest-dev__pytest-8399`, `scikit-learn__scikit-learn-10297`, `matplotlib__matplotlib-25479`, `pydata__xarray-3095`). The model echoed 60–100 lines of docstrings/methods verbatim (often including `123 | ` line-number prefixes) until hitting the `1024`-token output cap.
3. **Syntax regressions during revision:** Occurred on **2 / 10 tasks** (`astropy__astropy-8707` line 352 `unexpected indent` — inserted executable code inside a docstring; `pydata__xarray-3095` line 1952 `invalid syntax` — spliced `return` statements into the middle of `# of the underlying pandas.MultiIndex`).
4. **Severe single-file planning bias:** **8 / 10** benchmark tasks (`4/5` Dev + `4/5` Val) require edits across **2 distinct source files**. Frozen `v3.0` planned only **1 file** on **9 / 10 tasks** (and the sole 2-file plan on `matplotlib__matplotlib-25479` named two wrong files).
5. **Verified context-assembly defects (fixable in GraphLox, distinct from model ceiling):**
   - Secondary retrieval budget splitting (`0.72 / 0.28` of `2000` tokens) evicted the #3 ranked gold file on `matplotlib__matplotlib-24870` (`lib/matplotlib/contour.py`) and `pytest-dev__pytest-8399` (`src/_pytest/python.py`).
   - `plan_expansion_budget=600` rejected `HTTPDigestAuth.build_digest_header` (`83` lines, `~700` tokens) on `psf__requests-1766`, so the actual buggy line (`L147: base += ', qop=auth...'`) was never delivered.
   - Plan-expanded target symbol bodies were appended at the **end** of `enriched_context` after tests and unrelated files (`scikit-learn__scikit-learn-10297` received only `L1241–1256` docstring lines at block 0 and `RidgeClassifierCV.__init__` at the very end, causing the model to edit the docstring instead of `__init__`).

---

## 2. Complete Task-Level Forensic Table (All 10 Frozen `v3.0` Runs)

| Split | Task ID | Gold Files (Count) | Source Delivered in `v3.0` | Max Prompt / Sum (`num_ctx=4096`) | Failure Modes Observed | Root Cause Split |
|---|---|---:|---|---:|---|---|
| Dev | `django__django-16256` | 2 (`related_descriptors.py`, `contenttypes/fields.py`) | `related_descriptors.py` L1145–1199 + L890–942; `query.py`; `exceptions.py` | 2,712 / 3,256 | No-op edits on Attempts 0, 1, 2; missed `contenttypes/fields.py` | Model no-op collapse + missing 2nd gold file |
| Dev | `matplotlib__matplotlib-24870` | 2 (`contour.py`, `tri/_tricontour.py`) | `src/tri/_tri.h` (block 0!), `_tricontour.py` L47–84, `plot_types/arrays/contour.py`, `extern/agg24...h` | 3,065 / 3,297 | Applied 1-file patch (`_tricontour.py`); passed 65/65 existing tests; failed `test_bool_autolevel` | Secondary-split dropped `contour.py` + single-file plan + wrong logic (`levels = [0.5]` unused local) |
| Dev | `pydata__xarray-3993` | 2 (`dataarray.py`, `dataset.py`) | **Both** gold files delivered: `dataset.py` L6019–6076 (block 0), `dataarray.py` L3418–3455 (block 1) | 2,105 / 2,193 | Attempt 0 no-op; Attempts 1–2 hallucinated `def _integrate_one(self, coord, dim, **kwargs):` | Pure model reasoning + hallucination (both gold files were present!) |
| Dev | `pytest-dev__pytest-8399` | 2 (`python.py`, `unittest.py`) | `unittest.py` L91–126, L199–212 + expanded L119–185; `test_unittest.py`; `test_nose.py` | 2,796 / 3,820 | All 3 attempts hit `ct=1024` truncation; Attempt 0 echoed `100 \| ` line numbers | Secondary-split dropped `python.py` + model verbose copying / line-number echo |
| Dev | `scikit-learn__scikit-learn-10297` | 1 (`ridge.py`) | `ridge.py` L1241–1256 (docstring start) at block 0; `test_ridge.py` (791 tok); `__init__` appended at end | 2,544 / 3,568 | Duplicated docstring lines at L1254 (`ct=1024`), passed 28/28 existing tests, failed `test_ridge_classifier_cv_store_cv_values` | Context ordering (docstring at block 0, `__init__` at end) + model editing docstring |
| Val | `astropy__astropy-8707` | 2 (`card.py`, `header.py`) | `hdu/base.py`, `hdu/hdulist.py`, `header.py` L394–431 (block 2); `card.py` missing | 2,461 / 2,667 | Att 0 anchor miss; Att 1 inserted code inside docstring (`SyntaxError` L352); Att 2 hallucinated `def fromstring(cls, s):` | Missing `card.py` + model docstring-splice syntax error |
| Val | `django__django-13512` | 2 (`admin/utils.py`, `forms/fields.py`) | `models/fields/json.py`, `postgres/fields/jsonb.py`, `forms/fields.py` L1257–1271 (block 2), `test_models.py` | 2,401 / 2,657 | Edited error message string in `models/fields/json.py` instead of `forms/fields.py` / `admin/utils.py` | Model misdiagnosis (changed error text instead of `json.dumps(..., ensure_ascii=False)`) |
| Val | `matplotlib__matplotlib-25479` | 2 (`cm.py`, `colors.py`) | `_cm.py`, `galleries/.../colormaps.py`, `galleries/.../colormap-manipulation.py`, `_axes.py` | 2,619 / 3,164 | Att 0 anchor miss; Att 1 no-op (`ct=1024`); Att 2 truncated (`ct=1024`) | Retrieval miss (0/2 gold files, galleries noise) + model hallucinated `register_cmap` in `_cm.py` |
| Val | `psf__requests-1766` | 1 (`requests/auth.py`) | `requests/auth.py` L62–116 (block 0); `utils.py`; `test_requests.py`. **Buggy line L147 omitted!** | 2,592 / 2,993 | Att 0–2 omitted blank line L69 in `SEARCH`, repeating identical failed block on Att 1 & 2 | Plan expansion cap (`600` tok) rejected 83-line `build_digest_header` + model failed blank-line copy |
| Val | `pydata__xarray-3095` | 2 (`indexing.py`, `variable.py`) | `dataset.py` (block 0), `variable.py` L1914–1965 (block 1) + duplicated L1916–1963 at end | 2,656 / 3,680 | Att 0 echoed `1920 \| ` prefixes + hit `ct=1024`; Att 1 spliced `return` inside comment (`SyntaxError` L1952); Att 2 no-op | Missing `indexing.py` + duplicate context + model syntax corruption & no-op |

---

## 3. Frequency Summary of Verified Failure Causes (Across 10 Frozen `v3.0` Tasks)

| Failure Category | Tasks Affected | Evidence Source |
|---|---:|---|
| Multi-file task planned as single-file | 8 / 8 multi-file tasks | `workflow_state.plan.verified_existing_files` (len=1 on 9/10 tasks) |
| Model `SEARCH == REPLACE` no-op edit | 5 / 10 tasks | `compile_search_replace_to_diff_v29` deterministic error logs |
| Output capped at `num_predict=1024` | 4 / 10 tasks | Ollama `eval_count == 1024` in attempt telemetry |
| Secondary retrieval evicted a gold file | 2 / 5 Dev tasks | 1-pass `2000` vs 2-pass `0.72/0.28` ablation (`matplotlib-24870`, `pytest-8399`) |
| Syntax regression during revision | 2 / 10 tasks | Python `ast.parse` errors (`astropy-8707` L352, `xarray-3095` L1952) |
| Line-number prefix echoed into `SEARCH` | 2 / 10 tasks | Raw responses on `pytest-8399` Att 0, `xarray-3095` Att 0 |
| Target bug line omitted by expansion cap | 1 / 10 tasks | `psf__requests-1766` (`build_digest_header` L68–150 rejected by `600`-tok cap) |
| Silent `num_ctx=4096` prompt truncation | **0 / 10 tasks** | Exact `tiktoken` vs Ollama `prompt_eval_count` ratio `1.09–1.18` on all 44 calls |

---

## 4. Conclusion from Phase 1 Audit

Frozen `v3.0` did **not** suffer from silent `4096` prompt truncation, because its budgets (`2000 + 600`) kept every call under `3,820` total tokens. Instead, failures resulted from an **interaction** between four fixable context-assembly defects (budget dilution, expansion budget cap, inverted target placement, single-file planning) and fundamental **4-bit 7B model coding limits** (no-op edits, docstring-splice syntax errors, and inability to implement correct multi-line algorithmic fixes even when exact target functions are provided verbatim). Phases 3–6 isolate each factor experimentally.
