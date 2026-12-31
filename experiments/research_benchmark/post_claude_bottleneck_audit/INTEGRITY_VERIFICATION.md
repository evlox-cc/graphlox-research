# Integrity Verification Report (Phase 9)

**Audit Directory:** `experiments/research_benchmark/post_claude_bottleneck_audit/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Protected & Frozen Checksum Audit (`41 / 41 OK`)

| Protected Artifact Group | Manifest | Verified |
|---|---|---:|
| Protected core research (`ADCO v1.1/v1.2.1`, Spec 37, manifests) | `experiments/research_benchmark/environment/protected_checksums.json` | **11 / 11 OK** |
| Frozen `v2.8` candidate | `experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json` | **3 / 3 OK** |
| Frozen `v28-CR` candidate | `experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json` | **6 / 6 OK** |
| Frozen `v2.9` candidate | `experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json` | **6 / 6 OK** |
| Frozen `v3.0` candidate | `experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json` | **9 / 9 OK** |
| Frozen `v3.1` candidate | `experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json` | **6 / 6 OK** |
| **TOTAL** | — | **41 / 41 OK** |

---

## 2. Offline Test & Compliance Verification

- **Unit & Regression Test Suite (`pytest tests/unit/`):** **`243 / 243` PASSED** (`0` failed, `0` skipped), including `4 / 4` new `v3.2` regression tests in `tests/unit/product/test_v32_bottleneck_corrections.py`.
- **Paid External API Spend:** **\$0.00** (100% offline audit & local Docker replay of already-saved patches).
- **Model Downloads:** **0**.
- **40-Task Held-Out Dataset:** Strictly preserved **UNTOUCHED**.
- **Historical Results (`v2.8`, `v2.9`, `v3.0`, `v3.1`, `claude_sonnet_56_evaluation`):** 100% preserved and unmodified.
- **New Isolated Candidate Files:**
  - `src/graphlox/product/v32_bottleneck_corrections/__init__.py`
  - `src/graphlox/product/v32_bottleneck_corrections/swebench_evaluator.py`
  - `src/graphlox/product/v32_bottleneck_corrections/patch_safety_policy.py`
  - `src/graphlox/product/v32_bottleneck_corrections/retrieval_fixes.py`
  - `src/graphlox/product/v32_bottleneck_corrections/planning_fixes.py`
  - `tests/unit/product/test_v32_bottleneck_corrections.py`
- **Machine-Readable Evidence Files (`experiments/research_benchmark/post_claude_bottleneck_audit/`):**
  - `harness_replay_evidence.json`
  - `retrieval_ablation_v32_offline.json`
  - `root_cause_register.json` / `root_cause_register.csv`
  - `task_traceability.json` / `task_traceability.csv`
