# GraphLox — Coding Reliability Candidate Changelog (`v28-coding-reliability-candidate-01`)

**Date**: 2026-12-28 | **Candidate Version**: `2.8.1-coding-rc1`  
**Isolated Directory**: `src/graphlox/product/v28_coding_reliability/`  
**Regression Tests**: `tests/unit/product/test_v28_coding_reliability.py`  
**Research Protection**: Zero edits to ADCO v1.1, ADCO v1.2.1, Spec 37, Phase 4 protocols, v2.6, v2.7, or frozen `v28-research-candidate-01` (`11/11` protected + `3/3` frozen v2.8 checksums verified intact).

---

## Traceable Changes (Mapped 1-to-1 to Confirmed Forensic Root Causes)

| Change ID | Root Cause | File(s) Created | Exact Engineering Change | Verified Effect |
|---|---|---|---|---|
| **CR-01** | `RC-CODE-01A` | `v28_coding_reliability/engine.py` | Replaced overly broad `"example" in desc_low` substring check with strict explicit non-prod triggers (`examples/`, `docs/`, `doc/`, `tutorials/`, `asv_bench/`, `sphinx conf.py`, `update docs`, `fix tutorial`) and added `/testing/example_scripts/` to non-prod paths | Fixed `mwaskom__seaborn-3187` `examples/` flood (`FRec 0.00 -> 0.50`) |
| **CR-02** | `RC-CODE-02A` | `v28_coding_reliability/context_builder.py` | Implemented `CodingContextPacker._drill_down_python_spans()` for Python `CLASS` (header + `__init__` + top query-matching child methods) and `FILE` candidates (top query-matching functions over license headers); raised single-symbol body cap `75 -> 140` lines and `per_file_cap` (`0.68` @ 2K, `0.48` @ 4K); enforced relevance-first file ordering (`ranked_files`) | Dev 10 exact AST gold-symbol source-line coverage lifted **`8.6% -> 15.1%` (`1.76×`)** @ 2K and **`17.9% -> 27.1%` (`1.51×`)** @ 4K; irrelevant context reduced **`-10.2 pp`** @ 2K and **`-11.3 pp`** @ 4K |
| **CR-03** | `RC-CODE-05A` / `RC-CODE-07A` | `v28_coding_reliability/patch_pipeline.py` | Implemented `validate_unified_diff_strict()` (path confinement, duplicate file headers, strict grammar, exact hunk arithmetic) and `extract_search_replace_blocks()` + `compile_search_replace_to_diff()` (strict unique verbatim + deterministic unique uniform-indent matching -> `difflib.unified_diff`) | Lifted Dev 10 clean patch application **`0/10 -> 4/10` (`40%`)**, official Docker test execution **`0/10 -> 4/10`**, and produced first authentic official SWE-bench resolution (`scikit-learn__scikit-learn-10297`, `29/29` passed!) |
| **CR-04** | `RC-11` | `v28_coding_reliability/incremental_lexical.py` | Implemented `IncrementalLexicalStore.sync_from_graph()` performing atomic `O(changed_files)` SQLite upsert/delete on affected units, postings, and running corpus statistics + automatic corrupt-DB fallback to atomic `build_full()` | Cut `django/django` (`2,590` files) 1-file edit from **`10,145 ms -> 4,603 ms` (`2.20×` faster)** with **`100%` clean-rebuild BM25F score & rank equivalence** (`max_score_diff < 1e-9`) across edit, delete, rename, multi-file, and corrupt-cache recovery |
| **CR-05** | Verification | `tests/unit/product/test_v28_coding_reliability.py` | Added 4 comprehensive deterministic unit & equivalence tests covering CR-01..CR-04 plus v2.6/v2.7/frozen v2.8 isolation checks | Full offline test suite passes **`231 / 231`** (`0` regressions) |
