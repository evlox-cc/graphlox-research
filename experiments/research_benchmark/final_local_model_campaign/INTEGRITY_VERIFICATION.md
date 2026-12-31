# GraphLox Final Local Model Experiment — Integrity Verification

**Campaign:** `final_local_model_campaign`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Execution Scope:** Phase 1 (Protection Verification) and Phase 2 (Read-Only Hardware & Registry Compatibility Audit). Stopped at Phase 2 safety gate; zero models downloaded, zero source files modified, zero live LLM runs executed.

---

## 1. Protected & Frozen Checksum Verification (`41 / 41 OK`)

| Artifact Group | Manifest Path | Verified |
|---|---|---:|
| Protected research (`ADCO v1.1/v1.2.1`, Spec 37, manifests) | `experiments/research_benchmark/environment/protected_checksums.json` | **11 / 11 OK** |
| Frozen `v2.8` candidate | `experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json` | **3 / 3 OK** |
| Frozen `v28-CR` candidate | `experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json` | **6 / 6 OK** |
| Frozen `v2.9` candidate | `experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json` | **6 / 6 OK** |
| Frozen `v3.0` candidate | `experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json` | **9 / 9 OK** |
| Frozen `v3.1` candidate | `experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json` | **6 / 6 OK** |
| **Total Verified** | — | **41 / 41 OK** |

---

## 2. Research Boundary Compliance

- **Frozen `v3.1` workflow:** 100% unmodified (`6 / 6` checksums verified).
- **Previous benchmark results (`v2.8`, `v2.9`, `v3.0`, `v3.1`):** 100% unmodified.
- **Final 40-task Held-Out dataset:** Strictly preserved **UNTOUCHED**.
- **Model downloads / purchases:** **None** (`$0.00` spent; `gpt-oss:20b` not pulled).
- **Fabricated results:** **None** — Phases 3–7 benchmark reports (`MODEL_CONFIGURATION.md`, `DEVELOPMENT_BENCHMARK.md`, `VALIDATION_BENCHMARK.md`, `TASK_LEVEL_FAILURE_ANALYSIS.md`, `QWEN_VS_GPT_OSS_COMPARISON.md`) were intentionally not generated because the live experiment was stopped at the Phase 2 hardware safety gate.
