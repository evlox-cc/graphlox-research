# GraphLox — Coding Failure Forensic Audit (`30` Local Model Runs)

**Campaign**: Coding Success Investigation, Forensic Debugging & Remediation  
**Date**: 2026-12-28 | **Baseline Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee` (`main`)  
**Raw Evidence**: `experiments/research_benchmark/coding_reliability_campaign/forensics/forensic_30_runs.json`  
**Protected Checksums**: `11 / 11` protected research + `3 / 3` frozen `v28-research-candidate-01` verified intact prior to audit.

---

## 1. Executive Forensic Discovery

Prior aggregate results on `ollama_dev_10` (`10` repos × `3` arms = `30` runs, `qwen2.5-coder:7b` `Q4_K_M`, `2,000`-token budget, official SWE-bench `test_patch` Docker harness) showed a striking paradox:
- `v2.8` **nearly doubled file recall** (`45.8%` vs BM25 `23.3%`, v2.7 `30.8%`), yet achieved **`0/10` applied patches** and **`0/10` resolved tasks**.

End-to-end AST + patch-pipeline reconstruction of **all 30 raw runs** uncovered the actual root cause — **NOT** simply "the 7B model cannot code", but a **three-layer compounding failure**:

1. **Severe Context Body Truncation (`RC-CODE-02A`)**: Despite `45.8%` *file* recall, `v2.8`'s exact **AST gold-symbol source-line coverage** was only **`8.6%`** — **LOWER than BM25's `12.5%`!**
   - `v2.8` hit `100%` of gold files on `matplotlib__matplotlib-24870` (`0%` gold symbol lines!), `100%` on `scikit-learn__scikit-learn-10297` (`18%` lines — docstring ONLY, chopping off `RidgeClassifierCV.__init__`!), and `100%` on `pydata__xarray-3993` (`20%` lines — stopping 25 lines before `DataArray.integrate`!).
   - On `astropy__astropy-13398`, `v2.8` delivered lines `L1-18` (license header & imports!) of `intermediate_rotation_transforms.py`.
2. **Non-Production Attenuation Bug (`RC-CODE-01A`)**: In frozen `v2.8`, `"example" in desc_low` matched ordinary English `"for example"` in `mwaskom__seaborn-3187`, disabling `RC-10` and filling **all 6 context slots** with `examples/*.py` and `doc/sphinxext/tutorial_builder.py` (`0%` gold file recall).
3. **Raw Unified-Diff Hunk Arithmetic & Context Brittleness (`RC-CODE-05` / `RC-CODE-07`)**:
   - On `django__django-16256`, `v2.8` delivered `100%` of `get_or_create` & `update_or_create`, and `qwen2.5-coder:7b` wrote the **correct real Django fix (`async def acreate`, `aget_or_create`, `aupdate_or_create` with `sync_to_async` and `.alters_data = True`)** — yet failed ONLY because it wrote `@@ -1190,6 +1190,12 @@` instead of `@@ -1190,7 +1190,12 @@` (`Hunk #1 count mismatch`)!
   - **Counterfactual Hunk-Fix Diagnostic**: Recomputing ONLY `@@ -old,count +new,count @@` headers offline on all `14` `validation_failure` runs allowed **only `1 / 14`** (`sphinx-doc__sphinx-10673` v2.8) to pass `git apply --check`; the remaining `13 / 14` STILL failed `git apply` because missing target lines (`8.6%` line coverage) forced the model to hallucinate context lines and line numbers!

---

## 2. Primary Failure Taxonomy Across All 30 Runs

| Primary Category | Count (`N = 30`) | % | BM25 (`n=10`) | v2.7 (`n=10`) | v2.8 (`n=10`) | Description |
|---|---:|---:|---:|---:|---:|---|
| **`RC-CODE-01`** (Retrieval failure) | **13** | 43.3% | 6 | 4 | 3 | Zero gold files retrieved (`FRec = 0.00`) |
| **`RC-CODE-02`** (Context construction failure) | **7** | 23.3% | 1 | 3 | 3 | Gold file retrieved (`FRec > 0`), yet **`0%` of gold symbol source lines** delivered |
| **`RC-CODE-05`** (Patch-generation failure) | **7** | 23.3% | 1 | 3 | 3 | Gold lines delivered, failed unified-diff hunk arithmetic |
| **`RC-CODE-07`** (Patch application failure) | **3** | 10.0% | 2 | 0 | 1 | Valid diff failed `git apply` context/line-offset matching |
| **`RC-CODE-06`** (Extraction) / **`RC-CODE-09`** (Harness) | **0** | 0.0% | 0 | 0 | 0 | Zero extraction or Docker harness failures (`30/30` clean) |

---

## 3. Complete 30-Run Task-Level Forensic Timeline

| Task ID | Arm | FRec | GoldSym LineCov | Irrel Ratio | Tgt Gold File? | Valid Diff? | Applied? | Counterfactual Hunk-Fix Applies? | Earliest Failure Point | Primary RC |
|---|---|---:|---:|---:|---|---|---|---|---|---|
| `astropy-13398` | BM25 | 0.00 | 0.00 | 1.00 | No | Yes | **Yes** | N/A | Retrieval missed all 4 gold files (patched wrong file -> Docker F2P failed) | `RC-CODE-01` |
| `astropy-13398` | v2.7 | 0.25 | 0.00 | 0.85 | Yes | Yes | No | N/A | Hit `intermediate_rotation_transforms.py` but delivered only header lines | `RC-CODE-02` |
| `astropy-13398` | v2.8 | 0.25 | 0.00 | 0.82 | No | Yes | No | N/A | Delivered `L1-18` license header only (`0/63` gold lines) | `RC-CODE-02` |
| `django-16256` | BM25 | 0.50 | 0.50 | 0.50 | Yes | Yes | No | N/A | `git apply` context mismatch on `related_descriptors.py` | `RC-CODE-07` |
| `django-16256` | v2.7 | 0.50 | 0.29 | 0.44 | Yes | No | No | No | `Hunk #1..3` count mismatch on `related_descriptors.py` | `RC-CODE-05` |
| `django-16256` | v2.8 | 0.50 | 0.29 | 0.40 | Yes | No | No | No | Semantically right `async def acreate/aget_or_create` failed `@@ -6,+12 @@` vs `(-7,+12)` | `RC-CODE-05` |
| `matplotlib-24870` | BM25 | 0.00 | 0.00 | 1.00 | No | Yes | No | N/A | Missed `contour.py` & `_tricontour.py`; hallucinated `_axes.py:1234` | `RC-CODE-01` |
| `matplotlib-24870` | v2.7 | 0.00 | 0.00 | 1.00 | No | No | No | No | Missed both gold files; hallucinated `pyplot.py:1234` | `RC-CODE-01` |
| `matplotlib-24870` | v2.8 | **1.00** | **0.00** | 0.40 | Yes | No | No | No | Hit BOTH gold files yet delivered `L1542-1571` & `L99-143` (0% of `_process_args`/`_autolev`) | `RC-CODE-02` |
| `seaborn-3187` | BM25 | 0.00 | 0.00 | 1.00 | Yes | No | No | No | Missed gold files (`scales.py` guessed from prior knowledge -> apply failed) | `RC-CODE-01` |
| `seaborn-3187` | v2.7 | 0.00 | 0.00 | 1.00 | Yes | Yes | No | N/A | Missed gold files (`scales.py:377` guessed -> context mismatch) | `RC-CODE-01` |
| `seaborn-3187` | v2.8 | 0.00 | 0.00 | 1.00 | Yes | Yes | No | N/A | `"example"` prose bug disabled `RC-10`, filling 6/6 slots with `examples/` & `doc/` | `RC-CODE-01` |
| `requests-1921` | BM25 | 0.00 | 0.00 | 1.00 | No | Yes | No | N/A | Missed `requests/sessions.py`; edited `urllib3` | `RC-CODE-01` |
| `requests-1921` | v2.7 | 0.00 | 0.00 | 1.00 | No | Yes | No | N/A | Missed `requests/sessions.py`; edited `urllib3/util.py` | `RC-CODE-01` |
| `requests-1921` | v2.8 | 0.00 | 0.00 | 1.00 | No | No | No | No | Missed `requests/sessions.py`; retrieved `adapters.py`/`models.py`/`utils.py` | `RC-CODE-01` |
| `xarray-3993` | BM25 | 0.50 | 0.00 | 0.51 | Yes | Yes | No | N/A | Hit `dataset.py` but missed `integrate` (`L5966-6023`) | `RC-CODE-02` |
| `xarray-3993` | v2.7 | 0.50 | 0.00 | 0.52 | Yes | Yes | No | N/A | Hit `dataset.py` but missed `integrate` lines | `RC-CODE-02` |
| `xarray-3993` | v2.8 | **1.00** | 0.20 | 0.17 | Yes | Yes | No | N/A | Hit BOTH gold files, chopped `differentiate` at `L3458` (25L before `integrate`) -> apply failed | `RC-CODE-07` |
| `pylint-4551` | BM25 | 0.00 | 0.00 | 1.00 | No | Yes | No | N/A | Missed all 4 `pyreverse/` gold files | `RC-CODE-01` |
| `pylint-4551` | v2.7 | 0.00 | 0.00 | 1.00 | No | No | No | No | Missed all 4 `pyreverse/` gold files | `RC-CODE-01` |
| `pylint-4551` | v2.8 | 0.00 | 0.00 | 1.00 | No | No | No | No | Hit `pyreverse/__init__.py` only; missed `diagrams/inspector/utils/writer.py` | `RC-CODE-01` |
| `pytest-8399` | BM25 | 0.00 | 0.00 | 1.00 | No | No | No | No | Missed gold files; truncated at `1024` completion tokens | `RC-CODE-01` |
| `pytest-8399` | v2.7 | 0.50 | 0.00 | 0.53 | Yes | Yes | **Yes** | N/A | Applied cleanly to `unittest.py`, missed `python.py` & `cleanup` -> official F2P failed | `RC-CODE-02` |
| `pytest-8399` | v2.8 | 0.50 | 0.00 | 0.47 | Yes | Yes | No | N/A | Delivered `L87-130` (stopped 10 lines before `cleanup` at `L140`!) | `RC-CODE-02` |
| `sklearn-10297` | BM25 | **1.00** | 0.50 | 0.23 | Yes | No | No | No | `Hunk #3` count mismatch on `ridge.py` | `RC-CODE-05` |
| `sklearn-10297` | v2.7 | **1.00** | 0.18 | 0.61 | Yes | No | No | No | Docstring-only `L1237-1281` + `Hunk #4` count mismatch | `RC-CODE-05` |
| `sklearn-10297` | v2.8 | **1.00** | 0.18 | 0.62 | Yes | No | No | No | Docstring-only `L1237-1281` (`__init__` at `L1330` chopped off!) + `Hunk #2` mismatch | `RC-CODE-05` |
| `sphinx-10673` | BM25 | 0.33 | 0.25 | 0.60 | Yes | Yes | No | N/A | `git apply` trailing whitespace / context mismatch | `RC-CODE-07` |
| `sphinx-10673` | v2.7 | 0.33 | 0.18 | 0.55 | Yes | No | No | No | `Hunk #1` count mismatch (`-6,+10` vs `-6,+7`) | `RC-CODE-05` |
| `sphinx-10673` | v2.8 | 0.33 | 0.18 | 0.53 | No | No | No | **Yes** | `Hunk #1` count mismatch (`-6,+7` vs `-4,+6`); fixing header alone made `git apply` succeed | `RC-CODE-05` |
