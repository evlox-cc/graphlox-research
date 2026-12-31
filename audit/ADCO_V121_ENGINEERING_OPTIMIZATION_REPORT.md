# ADCO v1.2.1 Engineering Optimization Report

**Date**: 2026-12-25  
**Repository**: `/Users/asifrec/Desktop/graphlox` (base commit `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Scope**: Zero-math-change engineering optimizations for ADCO v1.2.1 (`Phases 1–4`) + read-only context-assembly & stopping analysis (`Phases 5–7`).  
**Frozen Research Integrity**: ADCO v1.1, frozen specs, Django task datasets, evaluation labels, and historical experiment records are 100% untouched.

---

## 1. Problems Discovered (Phase 0 Baseline Profile on Django)

On the indexed Django repository (`2,943` Python files, `58,719` symbols, `275,457` dependency edges), baseline ADCO v1.2.1 averaged **`40.364s`** per query (median `33.529s`, max `121.958s`):

| Component | Baseline Problem | Baseline Time (`task_001`) |
|---|---|---:|
| `compute_role_damped_ppr` (`intelligence.py`) | Rebuilt pure-Python adjacency dicts over 58,719 nodes & 275,457 edges per query + `sorted(adj[u])` inside 100 power iterations | `10.375 s` |
| `score_lexical_relevance` (`lexical.py` via `intelligence.py`) | Rebuilt `doc_tf`, `df`, and `char_trigrams` for all 58,719 symbols on every query | `6.894 s` |
| `extract_requirements_v121` (`intelligence.py`) | Full scan of 58,719 symbols × every requirement unit | `0.996 s` |
| `ADCOv121BlockTokenizer` & `render_compact_class_tier2` (`rendering.py`) | Rendered and ran `ast.parse()` on full Tier-3 class source *before* checking block cache | Part of `20.273 s` |
| `strict_greedy_fill` & `ADCOv121ObjectiveEvaluator` (`engine.py`, `objective.py`) | Recomputed `evaluate(merged)`, `has_span_conflict(merged)`, and `deduplicated_induced_edges()` from scratch for every `(candidate, tier)` trial | `9.253 s` (`B=1K`) / `20.273 s` (`B=4K`) |

---

## 2. Exact Files Changed (Scoped Implementation Only)

| File | Change Type | Summary |
|---|---|---|
| `src/graphlox/adco_v121/accel.py` | **NEW** | Reusable `ADCOv121GraphIndex` with automatic `compute_graph_fingerprint()` invalidation, cached SciPy CSR transition matrices for PPR, inverted BM25 + character-trigram + symbol-metadata indexes |
| `src/graphlox/adco_v121/intelligence.py` | Modified | Added `use_fast_engine: bool = True` to `extract_requirements_v121`, `compute_role_damped_ppr`, and `generate_candidates_v121`; original reference paths preserved under `use_fast_engine=False` |
| `src/graphlox/adco_v121/rendering.py` | Modified | Added SHA-256 content-hashed AST parse cache (`_AST_PARSE_CACHE`) and cache-first `SourceFile.content_hash` lookup in `ADCOv121BlockTokenizer` before calling `render_block()` / `ast.parse()` |
| `src/graphlox/adco_v121/objective.py` | Modified | Added `build_incremental_coverage()`, `matchable_coverage_from_best()`, `marginal_gain_incremental()`, and `update_incremental_coverage()` (`O(|bundle|)`) |
| `src/graphlox/adco_v121/engine.py` | Modified | Added `use_fast_engine: bool = True` to `strict_greedy_fill()` with O(1) span-conflict adjacency, pre-indexed universe induced-edge deltas, and incremental objective updates; reference loop preserved under `use_fast_engine=False` |
| `tests/unit/adco_v121/test_accel_equivalence.py` | **NEW** | 10 comprehensive regression, edge-case, cache-invalidation, and reference-vs-fast equivalence tests |

*(No changes were made to ADCO v1.1, `src/graphlox/intelligence/ppr.py`, `src/graphlox/optimization/`, `ADCOv121Config`, or any historical experiment records.)*

---

## 3. Measured Performance Benchmarks (Django: `58,719` Symbols, `275,457` Edges)

### Stage-by-Stage Warm Breakdown (`task_001`)

| Stage | Original Reference | Optimized (`use_fast_engine=True`) | Speedup |
|---|---:|---:|---:|
| Graph loading (SQLite, amortized) | `13.249 s` | `15.704 s` *(unchanged)* | `1.0×` |
| Cold index build (first query only) | — | `9.448 s` *(amortized across queries)* | — |
| Requirement extraction (`extract_requirements_v121`) | `0.996 s` | `0.612 s` | `1.6×` |
| Lexical scoring (`score_lexical_relevance`) | `6.894 s` | **`0.008 s`** | **`861.8×`** |
| Role-damped PPR (`compute_role_damped_ppr`) | `10.375 s` | **`0.318 s`** | **`32.6×`** |
| Context assembly & greedy opt (`B=4000`) | `20.273 s` | **`0.123 s`** *(30-run avg)* | **`164.8×`** |

### Full 30-Run Django Benchmark (All 15 Frozen Tasks × `1,000` & `4,000` Token Budgets)

| Metric | Original Live Django Runs (30) | Optimized Warm Runs (30) | Speedup |
|---|---:|---:|---:|
| **Mean Total Retrieval** | `40.364 s` | **`1.511 s`** | **`26.7×`** |
| **Median Total Retrieval** | `33.529 s` | **`1.430 s`** | **`23.4×`** |
| **p95 Total Retrieval** | `67.383 s` | **`2.287 s`** | **`29.5×`** |
| **Max Total Retrieval** | `121.958 s` | **`2.351 s`** | **`51.9×`** |
| **BlockTokenizer Cache Hit Rate** | — | **`99.1%`** (`711,445` hits / `6,649` misses) | — |
| **Peak Process RSS Memory** | — | `1,141.5 MB` | Stable on 16 GB RAM |

**Engineering Target (`< 2.0 s` representative Django retrieval)**: **MET** (`1.430 s` median, `1.511 s` mean).

---

## 4. Context-Assembly & Stopping Investigation (Phases 5–7, Isolated Analysis Only)

These findings represent **retrieval-policy changes** and were deliberately **NOT** applied to frozen ADCO v1.2.1:

### 4.1 Preserved Dependency-Edge Text (`547` edges across 30 Django runs)

| Representation | Total Tokens (30 Runs) | Reduction vs Verbose | Preserves 100% Edges? |
|---|---:|---:|---|
| **A. Current Verbose (`symbol_id` lines)** | `18,812` (`25.94%` of context) | Baseline | Yes |
| **B. Compact Qualified-Name (`u -calls-> v`)** | `10,631` | **`-43.5%`** (`-8,181` tok) | Yes |
| **C. Grouped Adjacency (`u calls: v1, v2`)** | `7,971` | **`-57.6%`** (`-10,841` tok) | Yes |
| **D. Top-10 Compact Edges** | `4,746` | **`-74.8%`** (`-14,066` tok) | No (pruned) |

### 4.2 Test-File Contamination & Stopping Behavior
- `tests/` files consumed **`20.40%`** (`14,796` tokens; `250/881` blocks) of GraphLox's context on non-test tasks. A task-aware policy (full weight for `TaskKind.TEST`, down-weighted `0.1×` or gated for `BUG_FIX`/`FEATURE`/`EXPLAIN` unless explicitly mentioned) should be evaluated as a separate ADCO v1.3 experiment.
- `budget_exhausted` occurred in **`26/30 (86.7%)`** runs while `coverage_sufficiency` triggered **`0/30`** times because natural-language prose keywords dilute `Cov_match < 0.90` and `epsilon_util = 1e-5` never stops packing. Calibrated precision-aware stopping is proposed as a separate ADCO v1.3 ablation.

---

## 5. Remaining Bottlenecks

1. **Graph loading from SQLite (`~15.7s`)**: Paid once per process; can be reduced further via binary/msgpack snapshot or lazy Tier-3 loading in future work.
2. **Cold index build (`~9.4s`)**: Paid once per repository snapshot (building inverted trigram + BM25 + CSR matrices for 58,719 symbols); amortized to `0.0s` across all subsequent queries.
3. **Requirement substring matching (`~0.61s` warm)**: Now the single largest remaining warm component (~40% of the 1.51s total); can be accelerated further via token-prefix indexing if sub-500ms latency is desired.
