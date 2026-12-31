# GraphLox Overnight Campaign — Dataset Manifest & Split Verification

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28

## 1. Corpus Overview

- **Source Benchmark**: SWE-bench Verified frozen Phase 4 manifest (`research/phase4_execution/phase4_manifest_80.json`)
- **Total Tasks**: **80** real-world Python bug-fix tasks across **12 repositories**
- **Local Git Snapshots Verified**: **80 / 80** under `/Users/asifrec/phase4_swebench_snapshots/`
- **Local Official SWE-bench Docker Images Verified**: **80 / 80**
- **Official Held-Out `test_patch` Diffs Verified**: **80 / 80** (`research/phase4_execution/swebench_test_patches.json["test_patches"]`)
- **Zero-Leakage Separation**:
  - Model-facing manifest (no gold files/symbols/test patches): `manifests/tasks_public_80.json`
  - Evaluation-only ground truth (never exposed to retrieval or models): `manifests/ground_truth_80_eval_only.json`

## 2. Deterministic Repository-Stratified Three-Way Split

Generated deterministically before any v2.8 engineering work (`seed = 42`, stratified per repository so all 12 repositories are represented across splits without overlap):

| Split | Retrieval Tasks | Model-Eval Subset | Role & Governance |
|---|---:|---:|---|
| **Development** | **20** | 10 | Failure diagnosis, root-cause verification, isolated v2.8 engineering iteration |
| **Validation** | **20** | 10 | Unseen generalization gate prior to freezing v2.8 (zero tuning on this split) |
| **Final Held-Out** | **40** | 20 | Strictly locked single-shot final evaluation after SHA-256 freeze of `v28-research-candidate-01` |
| **Total** | **80** | **40** | **100% disjoint splits (zero overlap)** |

## 3. Repository Distribution (12 Repositories, 80 Tasks)

| Repository | Total Tasks | Development | Validation | Final Held-Out | Domain |
|---|---:|---:|---:|---:|---|
| `django/django` | 32 | 8 | 8 | 16 | Web framework / ORM |
| `sphinx-doc/sphinx` | 8 | 2 | 2 | 4 | Documentation generator |
| `sympy/sympy` | 8 | 2 | 2 | 4 | Symbolic mathematics |
| `pydata/xarray` | 5 | 2 | 1 | 2 | N-dimensional labeled arrays |
| `pylint-dev/pylint` | 5 | 1 | 2 | 2 | Static analyzer / linter |
| `matplotlib/matplotlib` | 4 | 1 | 1 | 2 | Plotting / visualization |
| `psf/requests` | 4 | 1 | 1 | 2 | HTTP client library |
| `pytest-dev/pytest` | 4 | 1 | 1 | 2 | Testing framework |
| `scikit-learn/scikit-learn` | 4 | 1 | 1 | 2 | Machine learning library |
| `astropy/astropy` | 3 | 1 | 1 | 1 | Astronomy / astrophysics |
| `mwaskom/seaborn` | 2 | 0 | 0 | 2 | Statistical visualization |
| `pallets/flask` | 1 | 0 | 0 | 1 | Micro web framework |
| **Total** | **80** | **20** | **20** | **40** | **12 Python repositories** |

## 4. Official `test_patch` Integrity Smoke Verification

Before running any model evaluation, we verified that applying the official held-out `test_patch` to the unmodified base commit inside its official SWE-bench Docker image (`sweb.eval.x86_64.django__django-10554:latest`) reproduces the real bug:
- Command: `git apply /tmp/p/test.patch && /opt/miniconda3/envs/testbed/bin/python tests/runtests.py queries.test_qs_combinators`
- Result: **Exit code `1`** (`django.db.utils.DatabaseError: ORDER BY term does not match any column in the result set`), confirming authentic `fail_to_pass` verification.

## 5. Protected Research Artifact Checksums

All **11 protected research artifacts** (`experiments/research_benchmark/environment/protected_checksums.json`) covering ADCO v1.1, ADCO v1.2.1, Spec 37, and frozen Phase 4 manifests were verified SHA-256 intact before split creation, after v2.8 unit testing, before/after every evaluation checkpoint, and at campaign completion (`integrity/checksums_log.jsonl`).
