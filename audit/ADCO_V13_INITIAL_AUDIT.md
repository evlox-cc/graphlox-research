# ADCO v1.3 — Initial Repository & Experiment Audit (Phase 0)

**Date**: 2026-12-25  
**Repository**: `/Users/asifrec/Desktop/graphlox`  
**Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Repository State & Protected Checksums

- **ADCO v1.1 (`src/graphlox/optimization/`, `src/graphlox/intelligence/ppr.py`)**: Frozen, unmodified.
- **ADCO v1.2.1 (`src/graphlox/adco_v121/`)**: Contains the verified `26.7×` engineering acceleration layer (`accel.py`, `use_fast_engine=True`) with `30/30` (100.0%) byte-for-byte Django equivalence and `147/147` unit tests passing. **Frozen for the duration of ADCO v1.3 research** (SHA-256 recorded for all 10 files).
- **Django Live Benchmark Artifacts (`~/GraphLox-Live-Experiment/research/live_demo_django/`)**: Frozen and verified:
  - `tasks.json` SHA-256: `00277d243dcec9a85a291c7316b8ea69594c64bdea23d52d1c531078ae47c19b`
  - `evaluation_labels.json` SHA-256: `345421fb123426f6b3907f1a4dade446dcc29a47f21fba685309709e198ae47a`
  - Django indexed graph: `2,943` Python files, `58,719` symbols, `275,457` edges (`bb4be85f88aa`).

---

## 2. Existing Architecture & Verified v1.2.1 Engineering Layer

The existing pipeline in `src/graphlox/adco_v121/` provides:
1. `ADCOv121GraphIndex` (`accel.py`): Automatic fingerprint-invalidated SciPy CSR PPR matrices + inverted BM25/trigram/requirement indexes.
2. `ADCOv121BlockTokenizer` (`rendering.py`): Cache-first `SourceFile.content_hash` lookup + SHA-256 AST parse cache (`99.1%` hit rate on Django).
3. `ADCOv121ObjectiveEvaluator` & `strict_greedy_fill` (`objective.py`, `engine.py`): `O(|bundle|)` incremental objective coverage and pre-indexed universe induced-edge deltas.

---

## 3. Available Datasets & Missing Infrastructure

- **Available**: 15 frozen Django tasks (5 Understanding, 5 Bug Investigation, 5 Feature Implementation) at `1,000` and `4,000` token budgets (`30` diagnostic runs) with verified ground-truth file/symbol labels and executable worktree tests.
- **Missing Infrastructure (To Build in Steps 11–12)**:
  - Multi-turn cumulative agent token-accounting harness (`agent_accounting.py`) comparing Equal-Budget vs Natural-Exploration trajectories.
  - Oracle-context pilot & structured edit/test harness (`agent_accounting.py`) to validate model capability floor (`>= 35–45%`) before live runs.
  - Additional generalization repositories (`scikit-learn`, `pytest`) for future held-out evaluation after live approval.

---

## 4. Identified Research Risks & Recommended Implementation Structure

- **Risks**:
  1. Over-pruning edges or stopping too early could trade away GraphLox's `81.7%` file recall and `55.7%` symbol recall.
  2. Globally excluding `tests/` would penalize `TaskKind.TEST` or test-debugging tasks.
  3. Tuning stopping thresholds on the 15 Django tasks risks overfitting; Django must be treated strictly as a diagnostic/development split, with held-out evaluation on additional repos.
- **Recommended Structure**: Isolated package `src/graphlox/adco_v13/` reusing `CodeGraph`, `ADCOv121GraphIndex`, and `ADCOv121BlockTokenizer` read-only via clean interfaces, with experimental outputs written exclusively to `experiments/adco_v13/`.
