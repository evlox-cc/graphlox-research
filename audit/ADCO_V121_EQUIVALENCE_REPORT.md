# ADCO v1.2.1 Semantic & Output Equivalence Report

**Date**: 2026-12-25  
**Comparison**: Frozen Reference ADCO v1.2.1 (`use_fast_engine=False` & saved live Django benchmark artifacts) vs Optimized Engineering ADCO v1.2.1 (`use_fast_engine=True`)

---

## 1. Comparison Methodology

Equivalence was verified at two independent levels:
1. **Unit & Synthetic Edge-Case Suite** (`tests/unit/adco_v121/test_accel_equivalence.py`): Direct side-by-side execution of `use_fast_engine=False` vs `use_fast_engine=True` across empty graphs, single-node graphs, weighted directed graphs, cycles, disconnected/dangling nodes, decorators, async methods, nested/empty classes, cache invalidation on source-hash mutation, and multiple token budgets (`200`, `1,000`, `4,000`).
2. **Full 30-Run Real-World Django Replay**: Executed all 15 frozen Django tasks (`task_001`–`task_015`) at both `1,000` and `4,000` token budgets (`30` runs) on the `58,719`-symbol / `275,457`-edge Django graph and compared every output byte-for-byte against the saved original live benchmark files in `~/GraphLox-Live-Experiment/research/live_demo_django/runs/*/graphlox_*/`.

---

## 2. Component Equivalence Matrix

| Component | Original Reference | Optimized Engine | Equivalent? | Measured Differences |
|---|---|---|---|---|
| **Requirement Extraction (`extract_requirements_v121`)** | Full 58k symbol scan | Trigram-prefiltered exact match | **Yes (100% exact)** | `0` mismatches in `symbol_matches` or `matchable_requirements` |
| **Lexical Scoring (`score_lexical_relevance`)** | Full rebuild per query | Cached inverted BM25 + trigram arrays | **Yes (100% exact)** | `max_lex_diff = 0.000e+00` across candidate pool |
| **Role-Damped PPR (`compute_role_damped_ppr`)** | Pure-Python dict iteration | Cached SciPy CSR matrix-vector power iteration | **Yes (within `1e-12`)** | `max_ppr_diff = 6.106e-16` (IEEE-754 float64 summation order); `0` rank inversions |
| **Candidate Pool (`C` & `C_ext`)** | Reference pipeline | Accelerated pipeline | **Yes (100% exact)** | Identical `seeds`, `candidate_ids_c`, and `closed_universe_ids` |
| **Objective & Marginal Gain** | Full `evaluate(merged)` | `marginal_gain_incremental()` | **Yes (within `1e-12`)** | `abs_tol < 1e-12` on all tested bundles |
| **Induced Edges & Block Tokens** | Full edge scan + render-then-hash | Pre-indexed universe edges + cache-first `SourceFile.content_hash` | **Yes (100% exact)** | `30/30` exact token counts, `30/30` exact edge lists |
| **Final Selected Symbols & Tiers (Django 30 runs)** | Saved live benchmark `retrieval.json` | Optimized ADCO v1.2.1 | **Yes (`30/30` = 100.0%)** | `0` symbol differences, `0` tier differences |
| **Final Rendered Context Text (Django 30 runs)** | Saved live benchmark `context.txt` | Optimized ADCO v1.2.1 | **Yes (`30/30` = 100.0%)** | **100.0% byte-for-byte identical** across all 30 runs |

---

## 3. Numerical Tolerance & Determinism Conclusion

- The only measurable numerical difference occurs in SciPy CSR floating-point accumulation during PPR power iteration (`max_abs_diff = 6.106e-16`, IEEE-754 double-precision machine epsilon).
- Across all **30 real Django benchmark runs** and all **34 unit/regression tests**, this numerical epsilon produced **zero ranking changes, zero symbol selection changes, zero tier changes, zero token-count changes, and 30/30 (100.0%) byte-for-byte identical rendered contexts**.
- **Verdict**: The optimized ADCO v1.2.1 engineering implementation **legitimately qualifies as semantically equivalent** to frozen ADCO v1.2.1.
