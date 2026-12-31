# GraphLox — Final Integrity Verification Report (`v3.2.0` Release Freeze)

**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Complete Checksum Registry Verification (`48 / 48 OK`)

| Artifact Layer | Manifest | Verified |
|---|---|---:|
| Protected core research (`ADCO v1.1/v1.2.1`, Spec 37, manifests) | `experiments/research_benchmark/environment/protected_checksums.json` | **11 / 11 OK** |
| Frozen `v2.8` candidate | `experiments/research_benchmark/overnight_full_campaign/integrity/frozen_candidate_checksums.json` | **3 / 3 OK** |
| Frozen `v28-CR` candidate | `experiments/research_benchmark/coding_reliability_campaign/integrity/frozen_cr_checksums.json` | **6 / 6 OK** |
| Frozen `v2.9` candidate | `experiments/research_benchmark/source_debug_campaign/integrity/frozen_v29_checksums.json` | **6 / 6 OK** |
| Frozen `v3.0` candidate | `experiments/research_benchmark/v30_coding_intelligence_campaign/integrity/frozen_v30_checksums.json` | **9 / 9 OK** |
| Frozen `v3.1` candidate | `experiments/research_benchmark/v31_model_context_campaign/integrity/frozen_v31_checksums.json` | **6 / 6 OK** |
| **Frozen `v3.2.0` Final Candidate** | `experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json` | **7 / 7 OK** |
| **GRAND TOTAL** | — | **48 / 48 OK** |

---

## 2. Final Governance & Safety Verification

- **Offline Test Suite:** **`245 / 245` PASSED** (`0` failed, `0` skipped).
- **40-Task Held-Out Dataset:** **STRICTLY UNTOUCHED** (zero live or tuning runs; locked until explicit Phase 6 approval).
- **Unapproved Paid API Expenditure:** **\$0.00** during this completion/freeze stage (cumulative prior authorized Claude `v3.1` spend remains `\$1.061672 / \$5.00`; `\$3.9383` remaining).
- **Secret Hygiene:** Zero `sk-ant-` keys in any code, log, JSON, CSV, or report; `.env.local` git-ignored.
- **Historical Results:** 100% preserved and unmodified across all prior campaigns (`v2.6` through `claude_sonnet_56_evaluation`).
- **Phase 5 & Phase 6 Gate:** `run_matched_bm25_vs_v32.py` enforces fail-closed refusal without `--approve-spend-usd > 0` and verifies all `48 / 48` checksums on startup.
