# GraphLox Final Local Model Experiment — Final Research Decision

**Campaign:** `final_local_model_campaign`  
**Date:** 2026-12-29  
**Decision:** **STOP ALL LOCAL OLLAMA MODEL EXPERIMENTS — TRANSITION TO HOSTED CODING API FOR CONTROLLED EVALUATION**

---

## 1. Why Execution Stopped at Phase 2

1. **Hardware Safety Limit Exceeded:** `gpt-oss:20b` requires **`12.85 GiB` (`13.79 GB`)** for its native MXFP4 weights alone (verified via the Ollama registry manifest) and **`~14.4–15.0 GiB`** loaded at `num_ctx=8192`. This host (`Intel i9-9900K`, **`16.00 GiB` RAM**, CPU-only, `2.63 GiB` non-pageable kernel wired RAM, `1.85 GB` swap already active, plus Docker Desktop required for SWE-bench containers) has only **`13.37 GiB` theoretical max non-wired RAM** — creating a **`4.6–6.1 GiB` physical RAM deficit** that would cause OOM failure or severe SSD swap thrashing.
2. **No Unapproved Download:** `gpt-oss:20b` is not installed locally, and per Phase 2 rules no model was downloaded without approval.

---

## 2. Cumulative Evidence Across All Local Ollama Campaigns (`v2.8` → `v3.1`)

| Milestone | Best Local Retrieval / Planning | Best Local Applied Patch Rate | Official SWE-bench `fail_to_pass` Resolution (`qwen2.5-coder:7b`) |
|---|---|---:|---:|
| Frozen `v2.9` (1-shot) | Dev 90% / Val 40% file recall | 3 / 10 (30%) | **0 / 10 (0%)** |
| Frozen `v3.0` (7-step, `4096`) | Dev 70% / Val 50% file recall | 5 / 10 (50%) | **0 / 10 (0%)** |
| Frozen `v3.0` (`8192`) | Dev 70% / Val 50% file recall | **7 / 10 (70%)** | **0 / 10 (0%)** |
| Frozen `v3.1` Combined (`8192` + 5-Tier + Multi-File) | **Dev 100% file recall, 90% multi-file plan recall, 1st complete 2-file patch** | 1 / 5 (20%) | **0 / 5 (0%)** |

- Any model small enough to fit safely in `16 GB` RAM alongside macOS + Docker (`≤ 7B–8B` Q4, `~5.5 GB` loaded) hits the same coding-reasoning ceiling (`0 / 30` official F2P across `v3.0` + `v3.1`).
- Any stronger local model (`gpt-oss:20b`, `14B+`, `32B`) exceeds the physical RAM safely available on this `16 GB` CPU-only iMac alongside Docker SWE-bench containers.

---

## 3. Official Final Decision (Per Phase 8 Policy)

1. **STOP ALL LOCAL OLLAMA MODEL EXPERIMENTS.** Do **not** download or test `gpt-oss:20b`, Qwen 14B, Qwen 32B, DeepSeek, Devstral, or any other local Ollama model on this `16 GB` CPU-only host.
2. **Keep the Frozen `v3.1` Pipeline Intact:** GraphLox `v3.1` (`FiveTierContextOrganizer` + `MultiFilePlanner` + `V31CodingOrchestrator`) is already verified (`239/239` tests, `41/41` checksums, `100%` Dev gold-file recall, `90%` Dev multi-file plan recall) and ready without further local prompt tuning.
3. **Do NOT Run Held-Out (`40` tasks) Yet:** Keep the final 40-task Held-Out split untouched until a hosted coding model first validates official `fail_to_pass` resolution on the 5 Development and 5 Validation tasks.
4. **Recommended Next Controlled Experiment:** Fund an OpenRouter (or direct hosted coding API) budget and run the **exact frozen GraphLox `v3.1` Combined workflow** (with `SpendingGuard` and `allow_fallbacks=False`) using a frontier coding model (e.g., `anthropic/claude-sonnet-5.6` or `deepseek/deepseek-v3.2`) on the 5 Dev + 5 Val tasks, comparing directly against the measured `qwen2.5-coder:7b` baseline (`0/10`) and a BM25 baseline on the same hosted model.
