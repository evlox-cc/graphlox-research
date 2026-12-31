# GraphLox v2.3 — Phase 0 Baseline & Protection Audit

**Date**: 2026-12-27  
**Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)  
**Baseline Suite**: `207 / 207 PASSED` before v2.3 audit → **`211 / 211 PASSED`** (`24s`, `0` failures) after v2.3 fixes & regression tests.

## Protected Research Checksums (11 / 11 Exact Match)
All 11 protected files (`15_adco_v1_1_specification.md`, `28_adco_v1_2_1_specification.md`, `37_phase_4_preregistered_experiment_protocol.md`, `phase_4_dataset_manifest.json`, `swebench_test_patches.json`, `ppr.py`, `optimization/engine.py`, `optimization/objective.py`, `adco_v121/models.py`, Django `tasks.json`, Django `evaluation_labels.json`) verified 100% unchanged; `0` imports of `graphlox.product` in frozen namespaces.

## Baseline Performance Reference
- `psf/requests` (75 files): Cold `245.9 ms`, Warm `39.6 ms`, `0` integrity errors.
- `pylint-dev/pylint` (2,192 files): Cold `2,189.8 ms`, Warm `1,022.4 ms`, `0` integrity errors.
- `django/django` (2,989 files): Cold `12,280.4 ms`, Warm `3,742.4 ms`, `0` integrity errors.
