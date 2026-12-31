# GraphLox Phase 4 — Deterministic Staged Task Split (10 / 20 / 50)

**Locked Date**: 2026-12-26 (locked strictly BEFORE any frontier-model execution)  
**Machine-Readable Split**: `research/phase4_execution/phase4_task_split.json`  
**Split File SHA-256**: `ced609a2494e494e1c38db2f2eef8aaf1ab95d6551e133ab91b4168965f40b98`  
**Source Manifest**: `research/datasets/phase_4_dataset_manifest.json`  
**Manifest SHA-256**: `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a`  

---

## 1. Selection Method

- **Algorithm**: `deterministic_repository_stratified_round_robin` (`seed=42`).
- **Procedure**:
  1. Load all 80 held-out SWE-bench Verified tasks from the frozen manifest without modifying any task definition.
  2. Group tasks by `repository_id` (12 repositories total), sorting tasks by `task_id` within each group.
  3. Order the 12 repositories deterministically by `(-task_count, repository_id)`.
  4. Shuffle each repository's task list in-place using a single `random.Random(42)` instance.
  5. Pop tasks round-robin across the ordered repositories until all 80 tasks are assigned:
     - **Stage 1 (Initial Pilot)**: first **10 tasks** (`80` runs) -> covers **10 / 12 repositories** (maximum possible for 10 tasks).
     - **Stage 2 (Intermediate Validation)**: next **20 tasks** (`160` runs) -> covers **12 / 12 repositories** (`100%` repo coverage cumulatively across Stage 1 + Stage 2).
     - **Stage 3 (Final Execution)**: remaining **50 tasks** (`400` runs) -> completes all **80 / 80** frozen tasks (`640` total planned runs, `0` duplicates, `0` omissions).
- **Frozen Experiment Integrity**: The three stages together constitute ONE frozen 640-run experiment. Tasks must NOT be replaced or reordered based on interim results.

---

## 2. Stage 1 — Initial Pilot (10 Tasks, 80 Runs, 10 Distinct Repositories)

| # | Task ID | Repository | Required SWE-bench Docker Image |
|---:|---|---|---|
| 1 | `django__django-16256` | `django/django` | `swebench/sweb.eval.x86_64.django_1776_django-16256:latest` |
| 2 | `sphinx-doc__sphinx-8551` | `sphinx-doc/sphinx` | `swebench/sweb.eval.x86_64.sphinx-doc_1776_sphinx-8551:latest` |
| 3 | `sympy__sympy-19783` | `sympy/sympy` | `swebench/sweb.eval.x86_64.sympy_1776_sympy-19783:latest` |
| 4 | `pydata__xarray-3305` | `pydata/xarray` | `swebench/sweb.eval.x86_64.pydata_1776_xarray-3305:latest` |
| 5 | `pylint-dev__pylint-8898` | `pylint-dev/pylint` | `swebench/sweb.eval.x86_64.pylint-dev_1776_pylint-8898:latest` |
| 6 | `matplotlib__matplotlib-24870` | `matplotlib/matplotlib` | `swebench/sweb.eval.x86_64.matplotlib_1776_matplotlib-24870:latest` |
| 7 | `psf__requests-1724` | `psf/requests` | `swebench/sweb.eval.x86_64.psf_1776_requests-1724:latest` |
| 8 | `pytest-dev__pytest-10081` | `pytest-dev/pytest` | `swebench/sweb.eval.x86_64.pytest-dev_1776_pytest-10081:latest` |
| 9 | `scikit-learn__scikit-learn-25102` | `scikit-learn/scikit-learn` | `swebench/sweb.eval.x86_64.scikit-learn_1776_scikit-learn-25102:latest` |
| 10 | `astropy__astropy-13398` | `astropy/astropy` | `swebench/sweb.eval.x86_64.astropy_1776_astropy-13398:latest` |

### Stage 1 Docker Image Preflight Command (Run After Starting Docker Desktop)

```bash
cd /Users/asifrec/Desktop/graphlox && \
.venv/bin/graphlox eval check-images \
  --manifest research/datasets/phase_4_dataset_manifest.json \
  --task-split-file research/phase4_execution/phase4_task_split.json \
  --stage stage_1 \
  --format json
```

---

## 3. Stage 2 — Intermediate Validation (20 Additional Tasks, 160 Runs, 12 Repositories)

1. `mwaskom__seaborn-3187`
2. `pallets__flask-5014`
3. `django__django-11734`
4. `sphinx-doc__sphinx-10673`
5. `sympy__sympy-22080`
6. `pydata__xarray-6992`
7. `pylint-dev__pylint-4604`
8. `matplotlib__matplotlib-14623`
9. `psf__requests-1766`
10. `pytest-dev__pytest-8399`
11. `scikit-learn__scikit-learn-12682`
12. `astropy__astropy-8707`
13. `mwaskom__seaborn-3069`
14. `django__django-12741`
15. `sphinx-doc__sphinx-8120`
16. `sympy__sympy-20438`
17. `pydata__xarray-3993`
18. `pylint-dev__pylint-6386`
19. `matplotlib__matplotlib-25775`
20. `psf__requests-1921`

---

## 4. Stage 3 — Final Execution (50 Remaining Tasks, 400 Runs)

1. `pytest-dev__pytest-10051`
2. `scikit-learn__scikit-learn-10844`
3. `astropy__astropy-14369`
4. `django__django-13512`
5. `sphinx-doc__sphinx-8548`
6. `sympy__sympy-17318`
7. `pydata__xarray-6938`
8. `pylint-dev__pylint-4551`
9. `matplotlib__matplotlib-25479`
10. `psf__requests-1142`
11. `pytest-dev__pytest-5840`
12. `scikit-learn__scikit-learn-10297`
13. `django__django-16032`
14. `sphinx-doc__sphinx-7462`
15. `sympy__sympy-14248`
16. `pydata__xarray-3095`
17. `pylint-dev__pylint-6528`
18. `django__django-13121`
19. `sphinx-doc__sphinx-9461`
20. `sympy__sympy-13091`
21. `django__django-15561`
22. `sphinx-doc__sphinx-7590`
23. `sympy__sympy-16597`
24. `django__django-11885`
25. `sphinx-doc__sphinx-8593`
26. `sympy__sympy-13877`
27. `django__django-14376`
28. `django__django-13195`
29. `django__django-14011`
30. `django__django-12406`
31. `django__django-16315`
32. `django__django-13344`
33. `django__django-15629`
34. `django__django-14631`
35. `django__django-16631`
36. `django__django-11138`
37. `django__django-13212`
38. `django__django-14315`
39. `django__django-11333`
40. `django__django-14170`
41. `django__django-15103`
42. `django__django-11400`
43. `django__django-16560`
44. `django__django-11532`
45. `django__django-16263`
46. `django__django-16938`
47. `django__django-12325`
48. `django__django-15563`
49. `django__django-10554`
50. `django__django-12155`
