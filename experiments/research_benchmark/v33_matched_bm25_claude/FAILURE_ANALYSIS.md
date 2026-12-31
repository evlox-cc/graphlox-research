# Failure Analysis — Every Unresolved & Inconclusive Run

Out of **20 matched runs**, **15 resolved** (`6/10` `bm25`, `9/10` `graphlox_v33`), **4 were `UNRESOLVED`**, and **1 was `INCONCLUSIVE`** (raw Docker log proves true F2P failure). Zero runs suffered patch-safety test collisions or API/Docker infrastructure failures.

| # | Split | Task ID | Arm | Verdict | Primary Failure Cause | Verified Evidence |
|---:|---|---|---|---|---|---|
| 1 | DEV | `django__django-16256` | `bm25` | `UNRESOLVED` | **BM25 retrieval miss (`contenttypes/fields.py`)** | `FRec=0.50`; model patched only `related_descriptors.py` (`6/9` F2P passed, `3/9` generic async F2P ERRORED). `graphlox_v33` retrieved both and resolved (`9/9` PASSED). |
| 2 | DEV | `matplotlib__matplotlib-24870` | `bm25` | `UNRESOLVED` | **BM25 context starvation (`283` tok; tutorial noise)** | Model refused to emit SEARCH/REPLACE blocks on all 3 attempts: *"I can't produce exact edit blocks yet, because the code that needs changing wasn't included."* `graphlox_v33` delivered both gold files and resolved in 1 attempt. |
| 3 | VAL | `django__django-13512` | `bm25` | `INCONCLUSIVE`* | **BM25 retrieval miss (`admin/utils.py`)** + **Evaluator subTest format (`BUG-V33-11`)** | `FRec=0.50`; model patched only `forms/fields.py`. Raw Docker log confirms `AssertionError` on `test_json_display_for_field` (`Ran 35 tests ... FAILED (failures=1)`). `graphlox_v33` recovered `admin/utils.py` via AST `__init__.py` re-export provenance and resolved in 1 attempt (`35/35 OK`). |
| 4 | VAL | `matplotlib__matplotlib-25479` | `bm25` | `UNRESOLVED` | **Missing companion file (`lib/matplotlib/colors.py`)** | Both arms delivered `cm.py` (`FRec=0.50`) and omitted `colors.py` (`Colormap.__copy__`). Model patched `cm.py::register` identically on both arms without syncing `Colormap.__copy__` → `test_colormap_equals` & `test_set_cmap_mismatched_name` failed (`1` regression). |
| 5 | VAL | `matplotlib__matplotlib-25479` | `graphlox_v33` | `UNRESOLVED` | **Missing companion file (`lib/matplotlib/colors.py`)** | Same root cause: `colors.py` ranked `#6` but was excluded at the 5-file / `rel >= 0.62` packing boundary in `AdaptiveDepthContextPackerV33` (`FRec=0.50`). |

*\*Preserved strictly as `INCONCLUSIVE` in official verdict tables per §7 protocol; never rewritten.*

### Notable Non-Failure Observation
- **Zero `test_patch` collisions:** Unlike the earlier `v3.1` Claude run (where `scikit-learn-10297` collided on `test_ridge.py`), `AtomicPatchSafetyPipelineV33(PRODUCTION_ONLY_REJECT)` + `StructuredMultiFilePlannerV33` produced **0 blocked test edits and 100% clean test-patch application across all 19/19 generated patches**.
