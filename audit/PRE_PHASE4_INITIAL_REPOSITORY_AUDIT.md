# Pre-Phase-4 Initial Repository Audit (Stage 0)

**Date**: 2026-12-25 | **Repo**: `/Users/asifrec/Desktop/graphlox` | **Branch**: `main` | **HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee`  
**Django Repo**: `/Users/asifrec/GraphLox-Live-Experiment/django/` (`bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`, exact match)

## Working-Tree Classification

| Path | Git Status | Classification | Notes |
|---|---|---|---|
| `src/graphlox/adco_v121/{engine,intelligence,objective,rendering}.py`, `accel.py` | `M` / `??` | **B. Engineering optimization** | Zero-math-change acceleration (`30/30` byte-exact to frozen v1.2.1) |
| `tests/unit/adco_v121/test_accel_equivalence.py` | `??` | **B. Engineering optimization** | 10 equivalence & cache-invalidation tests |
| `src/graphlox/live_eval/{docker_runner,providers,store}.py`, `patch_validator.py` | `M` / `??` | **C. Evaluation infrastructure** | P0 Docker `test_patch`/conda/SymPy + image preflight + `ResumePolicy` + `patch_validator.py` |
| `tests/unit/live_eval/{test_docker_store_orchestrator_cli,test_phase4_readiness_hardening}.py` | `M` / `??` | **C. Evaluation infrastructure** | Regression & offline readiness tests |
| `research/phase4_execution/`, `research/PHASE4_*.md`, `GraphLox_Phase4_Execution_Package/` | `??` | **D. Experimental artifact** | Historical Dec 21–23 Phase 4 logs & backups (preserved untouched) |
| `src/graphlox/adco_v13/`, `tests/unit/adco_v13/`, `experiments/adco_v13/` | `??` | **E. Unrelated / deferred work** | Isolated ADCO v1.3 offline prototype (NOT imported or mixed into Phase 4) |
| `audit/` | `??` | **D. Experimental artifact** | Audit & readiness reports |
