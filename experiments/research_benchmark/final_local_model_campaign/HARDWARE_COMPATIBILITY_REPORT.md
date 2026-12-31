# GraphLox Final Local Model Experiment — Hardware Compatibility Report (`gpt-oss:20b`)

**Campaign:** `final_local_model_campaign`  
**Date:** 2026-12-29  
**Target Model:** `gpt-oss:20b` (official Ollama registry `library/gpt-oss:20b`)  
**Status:** **STOPPED AT PHASE 2 — HARDWARE INCOMPATIBLE FOR SAFE EXECUTION (MODEL NOT DOWNLOADED)**

---

## 1. Host Machine & Runtime Inspection

| Component | Measured Value |
|---|---|
| OS | macOS `15.8.4` (`Build 24H326`, x86_64) |
| CPU | `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz` (`8` physical / `16` logical cores) |
| GPU Acceleration (Ollama) | **None (`100% CPU` execution via `llamacpp`)** |
| Total Physical RAM | **`16.00 GiB`** (`17,179,869,184` bytes; `4,194,304` × 4 KB pages) |
| Available Disk Space (`/`) | `239 GiB` free of `466 GiB` (sufficient for download; **NOT** the blocker) |
| Ollama Version | `0.40.26` |
| Docker Desktop | Running (`ServerVersion=29.10.2`, VM `MemTotal=8,320,884,736` bytes [`7.75 GiB`], `NCPU=16`) |

---

## 2. Installed Ollama Models (`ollama list` / `ollama ps`)

`gpt-oss:20b` is **NOT installed locally** (and was **NOT** downloaded, per Phase 2 policy):

| Installed Model | Digest | Size |
|---|---|---:|
| `qwen2.5-coder:7b` | `dae161e27b0e` | 4.7 GB |
| `granite-code:8b` | `36c3c3b9683b` | 4.6 GB |
| `codegemma:7b-instruct` | `0c96700aaada` | 5.0 GB |
| `starcoder2:7b` | `1550ab21b10d` | 4.0 GB |
| `deepseek-coder:6.7b-instruct` | `ce298d984115` | 3.8 GB |

Currently loaded in Ollama (`ollama ps`): **none**.

---

## 3. Baseline Memory Utilization (Before Loading Any LLM)

| Memory Metric | Measured Value |
|---|---:|
| Non-pageable kernel wired RAM (`Pages wired down = 689,339`) | **2.63 GiB** |
| Active memory (`Pages active = 1,451,712`) | **5.54 GiB** |
| Inactive / reclaimable cache (`Pages inactive = 1,442,448`) | 5.50 GiB |
| Compressed memory footprint (`Pages occupied by compressor = 570,541`) | **2.18 GiB** (`6.91 GiB` stored compressed) |
| Immediately free physical pages (`Pages free = 31,516`) | **0.12 GiB (123 MB)** |
| Swap already in use (`vm.swapusage`) | **1.85 GB used** of `3.00 GB` allocated |
| Running process RSS breakdown | Chrome `6.04 GB`, Antigravity IDE `1.83 GB`, Docker idle `0.33 GB`, macOS/other `4.66 GB` (total `12.55 GiB`) |

---

## 4. Exact `gpt-oss:20b` Memory Requirements vs Available Hardware

Verified directly from the read-only Ollama registry manifest (`https://registry.ollama.ai/v2/library/gpt-oss/manifests/20b`, zero weights downloaded):

| Requirement | Value |
|---|---|
| Architecture | OpenAI `gpt-oss:20b` Mixture-of-Experts (`~21B` total params, `~3.6B` active params) |
| Native Quantization | MXFP4 (`~4.25` bits/param) |
| Exact Model Weight Blob (`application/vnd.ollama.image.model`) | **`12.85 GiB` (`13.79 GB`)** |
| Estimated KV Cache (`num_ctx=8192`) + `llamacpp` compute buffers | **`~1.5–2.2 GiB`** |
| **Estimated Loaded Footprint (`gpt-oss:20b` @ `num_ctx=8192`)** | **`14.4–15.0 GiB` (`15.5–16.1 GB`)** |
| Maximum Theoretical Non-Wired Physical RAM on Host (`16.00 - 2.63`) | **`13.37 GiB`** |
| Required Co-Resident Memory (Model + macOS Wired + IDE/OS + Docker SWE-bench Container) | **`20.6–22.1 GiB`** |
| **Physical RAM Deficit** | **`-4.6 to -6.1 GiB` (Exceeds total host RAM even with Chrome closed)** |

---

## 5. Feasibility Assessment (8192 Context & CPU-Only Execution)

1. **8192 Context Window Feasibility:** **NOT SAFE / NOT FEASIBLE.** The loaded `gpt-oss:20b` weights + `8192` KV cache (`~14.4–15.0 GiB`) already exceed the host's entire non-wired physical RAM (`13.37 GiB`) before counting macOS user-space processes, Antigravity IDE, or the Docker Desktop VM (`MemTotal = 7.75 GiB` configured) required to run SWE-bench containers in Step 5 and Step 7.
2. **CPU-Only Practicality:** **NOT PRACTICAL.** Even though `gpt-oss:20b` activates `~3.6B` parameters per token, all `12.85 GiB` of MoE expert weights must stay resident in physical RAM to avoid disk paging. On a `16.0 GiB` machine already using `1.85 GB` of swap, loading a `14.4–15.0 GiB` model forces heavy SSD swap thrashing across every token generation (or triggers immediate Ollama OOM refusal), making a 10-task × 4.6-call (`~46` LLM calls) benchmark unsafe and impractical.
3. **Comparison with Measured `qwen2.5-coder:7b` Reference:** `qwen2.5-coder:7b` (`4.7 GB` weights, `5.5 GB` loaded at `8192`) fit completely inside RAM with zero thrashing and still required **`595.4 s` (~10 min/task)** on `v3.1 Combined` (`50 min` for 5 Dev tasks). `gpt-oss:20b` requires **~2.7× more RAM** (`~14.5 GiB` vs `5.5 GB`) and cannot remain RAM-resident on this host.

---

## 6. Phase 2 Gate Decision

Per Phase 2 mandatory rules:
- **STOPPED before downloading `gpt-oss:20b`.**
- **No models downloaded; no external spend incurred (\$0.00).**
- **Phases 3–7 were not executed** because the host hardware (`16 GB RAM`, CPU-only Intel i9-9900K + Docker Desktop) cannot safely support `gpt-oss:20b` at `num_ctx=8192`.
