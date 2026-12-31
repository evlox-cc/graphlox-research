# GraphLox — Engineering Optimization Verification

**Date**: 2026-12-25  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)

## Verification Table

| Reported Optimization | Location Inspected | Classification | Evidence / Notes |
|---|---|---|---|
| `src/graphlox/adco_v121/accel.py` | `src/graphlox/adco_v121/accel.py` | **PRESENT BUT UNCOMMITTED** | Untracked file (`??`); implements `ADCOv121GraphIndex` and `compute_graph_fingerprint()` |
| Reusable sparse CSR graph index | `src/graphlox/adco_v121/accel.py` (`CachedPPRMatrix`, `get_ppr_matrix`) | **PRESENT BUT UNCOMMITTED** | Uses `scipy.sparse.csr_matrix` cached by `(task_kind, gamma_mod, gamma_cls)` with fingerprint invalidation |
| Cached PPR implementation | `src/graphlox/adco_v121/intelligence.py` (`compute_role_damped_ppr`) | **PRESENT BUT UNCOMMITTED** | Modified (`M`); delegates to `ADCOv121GraphIndex.compute_role_damped_ppr` when `use_fast_engine=True`; reference preserved under `False` |
| Inverted token / trigram indexes | `src/graphlox/adco_v121/accel.py` (`_bm25_postings`, `_tri_postings`) | **PRESENT BUT UNCOMMITTED** | Vectorized NumPy BM25 + character-trigram + requirement matching |
| AST / rendering cache | `src/graphlox/adco_v121/rendering.py` (`_AST_PARSE_CACHE`, `_rendered_cache`) | **PRESENT BUT UNCOMMITTED** | Modified (`M`); cache-first `SourceFile.content_hash` lookup before `render_block()` / `ast.parse()` |
| Incremental objective evaluation | `src/graphlox/adco_v121/objective.py` (`marginal_gain_incremental`) | **PRESENT BUT UNCOMMITTED** | Modified (`M`); `O(|bundle|)` coverage tracking |
| Span-conflict adjacency & induced-edge index | `src/graphlox/adco_v121/engine.py` (`strict_greedy_fill`) | **PRESENT BUT UNCOMMITTED** | Modified (`M`); `conflict_adj` + `edge_adj` pre-indexed per universe |
| Equivalence tests | `tests/unit/adco_v121/test_accel_equivalence.py` | **PRESENT BUT UNCOMMITTED** | Untracked (`??`); 10 unit/equivalence tests (`34/34` v1.2.1 tests pass; `30/30` Django byte-exact verified) |

## Discrepancy Explanation
All 8 reported engineering optimizations **physically exist and are verified in `/Users/asifrec/Desktop/graphlox`**, but none have been committed to Git yet (`HEAD` remains `efcfc15`). Before any formal Phase 4 rerun, these changes should be reviewed and committed on a dedicated branch or commit so experiment metadata records an unambiguous Git SHA.
