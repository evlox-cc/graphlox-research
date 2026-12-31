# Stage 07 — Frozen Protocol & Dataset Integrity Audit

> **Timestamp:** `2026-12-21T20:11:00+0530`  
> **Stage:** 07 — Frozen Protocol and Dataset Integrity  
> **Status / Verdict:** **`PASS (Manifest & Protocol Bit-Exact; 80/80 Local Repo Snapshots Not Yet Provisioned)`**

## 1. Frozen File SHA-256 Verification

Verified directly via `shasum -a 256` and `.venv/bin/graphlox eval validate-manifest`:

| Frozen Artifact | Expected SHA-256 | Measured SHA-256 | Match? |
|---|---|---|---|
| `research/37_phase_4_preregistered_experiment_protocol.md` | `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` | `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8` | **EXACT MATCH** |
| `research/datasets/phase_4_dataset_manifest.json` | `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` | `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a` | **EXACT MATCH** |

## 2. Dataset Manifest Structural Integrity

- **Split Assignment:** `HELD_OUT_PRIMARY_TEST` (`disjoint_from_development_repos_verified: true`)
- **Task Count:** `80` total, **`80` unique `task_id`s** (`0` duplicates)
- **Categories:** `75` `bug_fix`, `5` `feature`
- **Repositories (`12`):** `django/django` (32), `sphinx-doc/sphinx` (8), `sympy/sympy` (8), `pydata/xarray` (5), `pylint-dev/pylint` (5), `matplotlib/matplotlib` (4), `psf/requests` (4), `pytest-dev/pytest` (4), `scikit-learn/scikit-learn` (4), `astropy/astropy` (3), `mwaskom/seaborn` (2), `pallets/flask` (1).
- **Evaluation Labels Present:** `80/80` `expected_files_evaluation_only`, `80/80` `expected_symbols_evaluation_only`.
- **Evaluation-Label Leakage Audit:** `grep -rn "expected_files\|expected_symbols" src/graphlox/live_eval/` confirmed these fields are referenced **exclusively** in `dataset.py` (manifest loader) and `analysis.py` (post-hoc ContextBench P/R/F1), with **zero references** in `agent.py`, `orchestrator.py`, or any retrieval arm.

## 3. Local Snapshot Status (`research/datasets/phase_4_snapshot_verification.json`)

- `base_commit_sha1_valid_count`: `80 / 80`
- `snapshots_verified_count`: `0 / 80`
- `snapshots_missing_count`: **`80 / 80`** (`unavailable_not_checked_out` — per Stage 03/09 restrictions, no SWE-bench repositories or Docker images have been downloaded yet).
