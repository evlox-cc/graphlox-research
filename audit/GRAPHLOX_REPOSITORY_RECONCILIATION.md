# GraphLox — Repository Identity & Artifact Reconciliation

**Date**: 2026-12-25  
**Mode**: Strictly Read-Only Audit

## 1. Verified Repository Identity
- **Absolute Path**: `/Users/asifrec/Desktop/graphlox`
- **Current Branch**: `main` (tracks `origin/main`)
- **Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee` (`after first push`)
- **Recent Commits**:
  - `efcfc15` — `after first push`
  - `f80cc5d` — `first commit`
  - `5bd9499` — `chore: initialize GraphLox research and engineering workspace`

## 2. Working-Tree Status Summary
The repository has **uncommitted modifications and untracked directories** relative to `HEAD` (`efcfc15`):
- **Modified (tracked)**:
  - `src/graphlox/adco_v121/{engine,intelligence,objective,rendering}.py` (ADCO v1.2.1 acceleration hooks)
  - `src/graphlox/live_eval/{docker_runner,providers}.py` (Phase 4 P0 Docker `test_patch` / conda `testbed` / SymPy `bin/test` fixes)
  - `tests/unit/live_eval/test_docker_store_orchestrator_cli.py` (P0 regression test)
- **Untracked**:
  - `src/graphlox/adco_v121/accel.py`, `tests/unit/adco_v121/test_accel_equivalence.py`
  - `src/graphlox/adco_v13/`, `tests/unit/adco_v13/`, `experiments/adco_v13/` *(earlier offline prototype work)*
  - `audit/`, `GraphLox_Phase4_Execution_Package/`, `research/phase4_execution/`, `research/PHASE4_*.md`

## 3. Protected Research Artifacts — Recalculated SHA-256 Checksums

| Protected Artifact | Status | Verified SHA-256 |
|---|---|---|
| `research/28_adco_v1_2_1_specification.md` | **INTACT** | `22fe3805a742d13ae7e026384ee615e30a97771fd9a3aaa5b483189852119702` |
| `research/37_phase_4_preregistered_experiment_protocol.md` | **INTACT** | `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` |
| `research/datasets/phase_4_dataset_manifest.json` | **INTACT** | `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` |
| `research/phase4_execution/swebench_test_patches.json` | **INTACT** | `e509efb128f930d1f0da1f8cfbdb2ae6a16db7789b96305bb75721d974c7b3f1` |
| `src/graphlox/intelligence/ppr.py` (ADCO v1.1) | **INTACT** | `35eaeb467e1548b084b8cd16d57ebd77bb88e37664fbc35ab12d153df09aadc8` |
| `src/graphlox/optimization/engine.py` (ADCO v1.1) | **INTACT** | `d386f57511a3eeeb36b294838707d08a2ca05350873311058221854bd5f35f97` |
| `src/graphlox/optimization/objective.py` (ADCO v1.1) | **INTACT** | `88451d448ce6c275522efce3b16c88dd9ee2876e3d4bd0be070e792fb17a5c36` |

## 4. Key Discrepancy Explained
Earlier audits that inspected only committed Git `HEAD` (`efcfc15`) or files solely inside `/Users/asifrec/Desktop/graphlox` could not see:
1. The ADCO v1.2.1 engineering optimizations (`accel.py` + hooks), because they are **present in the working tree but uncommitted**.
2. The Dec 23–24 Django benchmark raw artifacts, because they were intentionally isolated outside the GraphLox repo at `~/GraphLox-Live-Experiment/research/live_demo_django/` (and mirrored to `~/Desktop/GraphLox_Django_Benchmark_Results/`).
