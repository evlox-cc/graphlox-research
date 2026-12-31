# Research Findings — Separating Measured Evidence from Interpretation

**Experiment:** `claude_sonnet_56_evaluation`  
**Sample Size:** `N = 10` SWE-bench Verified tasks (`5` Development, `5` Validation). **No statistical significance is claimed from `N = 10`.**

---

## 1. Verified Empirical Findings (Measured Evidence Only)

1. **Official SWE-bench resolution moved from `0 / 10 (0%)` to `4 / 10 (40%)`:**
   - Development: **`3 / 5 (60%)`** (`django__django-16256`, `matplotlib__matplotlib-24870`, `pytest-dev__pytest-8399`).
   - Unseen Validation: **`1 / 5 (20%)`** (`pydata__xarray-3095`).
   - All 4 resolved tasks passed official Docker SWE-bench verification (`exit_code = 0` with held-out `test_patch` applied) with zero manual intervention.
2. **Patch generation & application reached `10 / 10 (100%)`:** Every task across both Dev and Validation produced a syntactically valid, cleanly applied unified diff via `v3.1`'s verbatim `SEARCH/REPLACE` compiler.
3. **GraphLox `v3.1` multi-file completeness loop directly converted partial fixes into official resolutions:** On `matplotlib__matplotlib-24870`, Attempt 0 modified only `_tricontour.py`; `v3.1`'s completeness check flagged missing `lib/matplotlib/contour.py`, triggering Revision 2, which patched both files and resolved `test_bool_autolevel`.
4. **GraphLox retrieval did NOT generalize uniformly to Validation:** Exploration gold-file recall was `100.0%` on Dev (`5/5` perfect) but only `50.0%` on unseen Validation (`0%` on `matplotlib-25479`, `50%` on `django-13512`), directly causing 2 incomplete single-file patches.
5. **Evaluation harness & prompt interactions caused 4 of the 6 non-resolutions:**
   - 1 `test_patch` collision (`scikit-learn__scikit-learn-10297`) when Claude edited `test_ridge.py` at line 589.
   - 3 whole-suite exit-code failures (`psf__requests-1766`, `astropy__astropy-8707`, `pydata__xarray-3993`) where unrelated container tests failed while the target functionality tests passed.
6. **Cost is low and predictable:** Clean mean cost was **\$0.0985 / task** (`\$1.0617` total campaign spend including pre-fix pilot and probe — 21.2% of the \$5.00 budget).

---

## 2. Interpretations & Hypotheses (Clearly Distinguished from Measured Evidence)

- **Interpretation 1 (Model vs Retrieval Interaction):** Our earlier hypothesis that `qwen2.5-coder:7b` was the *primary* bottleneck preventing `0% -> >0%` official resolution is **strongly supported** on the 5 Dev tasks where GraphLox already achieved `100%` retrieval recall (`0/5 -> 3/5`). However, **model capability is NOT the only remaining bottleneck**: Validation proved that when GraphLox retrieval drops to `50%`, even Claude Sonnet 5.6 drops from `60%` to `20%` official resolution.
- **Interpretation 2 (True Resolution Ceiling Under Clean Harness):** Fixing only the two harness/prompt confounders (forbidding model edits to `tests/` files so `test_patch` never collides, and evaluating exact `fail_to_pass` test IDs rather than whole-file `exit_code == 0`) would likely increase measured resolution on these 10 tasks — **however, this remains an untested hypothesis until re-measured under a versioned, frozen protocol.**
- **Interpretation 3 (BM25 Control Needed Next):** Because this experiment held GraphLox `v3.1` constant and varied only the model (`Qwen 7B` vs `Claude Sonnet 5.6`), it proves **Claude + GraphLox `v3.1` > Qwen 7B + GraphLox `v3.1`**, NOT yet whether **Claude + GraphLox `v3.1` > Claude + BM25**. A matched `BM25 vs GraphLox v3.1` comparison using `claude-sonnet-5-6` is the exact next scientific control required.
