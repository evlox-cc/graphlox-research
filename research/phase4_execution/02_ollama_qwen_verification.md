# Stage 02 — Ollama & Qwen2.5-Coder 7B Verification

> **Timestamp:** `2026-12-21T20:08:08+0530`  
> **Stage:** 02 — Ollama and Qwen Verification  
> **Status / Verdict:** **`PASS`** *(Model, digest, quantization, and `num_ctx=8192` verified; independent cold-cache repeatability deferred to Stage 05)*

## 1. Ollama Runtime Verification

- **Binary / App:** `/usr/local/bin/ollama` and `/Applications/Ollama.app`
- **Version:** `0.40.25` (`ollama --version`, exit code `0`)
- **Daemon:** Running locally at `http://127.0.0.1:11434`

## 2. Verified Model Metadata (`ollama list` & `ollama show qwen2.5-coder:7b`)

| Field | Verified Value |
|---|---|
| **Model Name** | `qwen2.5-coder:7b` |
| **Digest (ID)** | `dae161e27b0e` |
| **Architecture** | `qwen2` |
| **Parameters** | `7.6B` |
| **Quantization** | `Q4_K_M` |
| **Disk Size** | `4.7 GB` |
| **Native Context Length** | `32768` |
| **Embedding Length** | `3584` |
| **Loaded Runtime Footprint (Prior Verified Smoke Test)** | `5.5 GB`, `100% CPU`, `CONTEXT: 8192`, `RUNNER: llamacpp` |
| **Current `ollama ps` (`20:08:08+0530`)** | Unloaded (idle; auto-unloaded after keep-alive expiry) |

## 3. Protocol Inference Settings Compatibility

Verified against `http://127.0.0.1:11434/api/generate` (local-only, `$0.00` `local_zero_billing`):
- `temperature = 0.0` — Accepted
- `top_p = 1.0` — Accepted
- `seed = 42` — Accepted
- `num_ctx = 8192` — Accepted and confirmed active in `ollama ps` (`CONTEXT: 8192`)
- `num_predict = 2048` — Accepted

> **Note:** Parameter acceptance is **not** proof of cold-cache determinism. Independent cold-cache repeatability is explicitly deferred to **Stage 05**.
