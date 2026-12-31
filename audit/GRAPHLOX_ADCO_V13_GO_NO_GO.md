# GraphLox — ADCO v1.3 Go / No-Go Decision

**Date**: 2026-12-25  
**Decision**: **DEFER formal ADCO v1.3 promotion / live benchmarking (keep offline prototype strictly isolated)**

## 1. Evidence-Based Rationale
1. **Primary Scientific Question Is Still Unanswered**: Because the Dec 23 Phase 4 local run (`qwen2.5-coder:7b`) suffered a `0 / 640` capability floor and the Dec 23 Django benchmark suffered a `3 / 30` vs `3 / 30` capability/diff floor, we still do **not** know whether frozen **ADCO v1.2.1** improves (or is non-inferior to) `bm25_flat` on downstream coding-task resolution with a capable model.
2. **Changing the Algorithm Before Measuring v1.2.1 Confounds Attribution**: Promoting ADCO v1.3 changes (grouped edges, test-file gating, precision-aware early stopping) before completing the preregistered Phase 4 frontier-model comparison of `adco_v1_2_1` vs `adco_v1_1` and `bm25_flat` would violate clean scientific attribution and risk invalidating Spec 37's preregistered baseline.
3. **Current Status of Existing Untracked ADCO v1.3 Files**: Offline prototype files currently exist untracked under `src/graphlox/adco_v13/` and `experiments/adco_v13/` (zero modifications to `adco_v1_1` or `adco_v1_2_1`). They should remain strictly isolated / deferred — **not** merged into the Phase 4 live core arms.

## 2. Exact Phase 4 Evidence Required Before Approving ADCO v1.3
ADCO v1.3 should only move from deferred offline prototype to live evaluation **after** the Phase 4 frontier-model 640-run experiment delivers:
1. **Verified non-floor task resolution** (`>= 30%` overall resolve rate across arms) on the 80 held-out SWE-bench Verified tasks.
2. **Definitive `P1` and `P2` outcomes** (`adco_v1_2_1` vs `adco_v1_1` and `bm25_flat`) with Holm-adjusted McNemar tests and paired bootstrap 95% CIs.
3. **Failure-mode attribution on a capable model**: Empirical evidence showing whether `adco_v1_2_1`'s remaining failures on a frontier model are caused by edge-text overhead (`23.9%`), `tests/` noise (`23.9%`), or budget-filling — confirming which v1.3 mechanisms are actually needed.
