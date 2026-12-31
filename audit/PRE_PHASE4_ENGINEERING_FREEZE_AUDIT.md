# Pre-Phase-4 Engineering Freeze Audit (Stage 1)

**Date**: 2026-12-25

## 1. ADCO v1.2.1 Optimization Verification
All 9 acceleration components verified present and active in `src/graphlox/adco_v121/`:
- Reusable `ADCOv121GraphIndex` with deterministic `compute_graph_fingerprint()` invalidation (`accel.py`)
- Cached SciPy CSR PPR (`CachedPPRMatrix`)
- Vectorized NumPy BM25 & character-trigram inverted indexes
- Trigram-prefiltered requirement extraction
- SHA-256 content-hashed AST parse cache & cache-first `SourceFile.content_hash` rendering (`rendering.py`)
- `O(|bundle|)` incremental objective evaluation (`objective.py`)
- `O(1)` span-conflict adjacency & pre-indexed universe induced edges (`engine.py`)
- Reference execution paths preserved under `use_fast_engine=False`.

## 2. Verified Equivalence & Performance
- **Django 30-Run Equivalence**: **`30 / 30 (100.0%)`** byte-for-byte identical rendered contexts & token counts (`V1` vs `V2`).
- **Warm Retrieval Speedup**: `40.364s` (V1) -> `1.572s` (V2 mean) / `1.524s` (median) (**`25.7×`** speedup).
- **Protected Checksums Verified Identical**:
  - `research/28_adco_v1_2_1_specification.md`: `22fe3805...19702`
  - `research/37_phase_4_preregistered_experiment_protocol.md`: `28ed2633...0fcc8`
  - `research/datasets/phase_4_dataset_manifest.json`: `feefd925...f144a`
  - ADCO v1.1 `ppr.py` (`35eaeb46...`), `optimization/engine.py` (`d386f575...`), `optimization/objective.py` (`88451d44...`).
