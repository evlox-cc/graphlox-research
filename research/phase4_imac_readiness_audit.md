# Phase 4 iMac Local Environment & 7B Feasibility Audit

> **Date:** 2026-12-21  
> **Host:** `iMac19,1` (Intel Core i9-9900K, 16 GB RAM, `x86_64`, macOS 15.8.4)  
> **Scope:** Read-only readiness audit for GraphLox Phase 4 local `qwen2.5-coder:7b` (`Q4_K_M`, `num_ctx = 8192`) inference and SWE-bench Docker validation.  
> **Frozen Protocol References:**  
> - `research/37_phase_4_preregistered_experiment_protocol.md` (Stage 4.3 — FROZEN)  
> - `research/36_phase_4_model_provisioning_report.md` (Stage 4.2)  
> **Overall Readiness Verdict:** **`BLOCKED`** *(Missing local software dependencies + high risk of breaching the frozen `180s` per-episode timeout under CPU-only `x86_64` inference at `B = 4000`)*

---

## 1. Hardware Inspection

| Component | Verified Value | Notes |
|---|---|---|
| **Model Identifier** | `iMac19,1` | 2019 27-inch Retina 5K iMac |
| **CPU Model & Generation** | `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz` | 9th Gen Intel Core (Coffee Lake Refresh), 8 physical cores / 16 logical threads (Hyper-Threading enabled), 256 KB L2/core, 16 MB L3 |
| **CPU Architecture** | `x86_64` | Native `linux/amd64` Docker compatibility (no emulation) |
| **Total Physical RAM** | `16 GB` (`17,179,869,184` bytes / `16.0 GiB`) | Idle `vm_stat`: `~2.41 GiB` wired, `~5.39 GiB` active, `~6.60 GiB` inactive |
| **GPU Model & VRAM** | AMD Radeon Polaris / Ellesmere family (`AMDRadeonX4000_AMDEllesmereGraphicsAccelerator`) — **exact sub-model & VRAM `UNKNOWN`** | `system_profiler SPDisplaysDataType` returned no output in the current shell environment; `iMac19,1` Ellesmere ships with Radeon Pro 570X (4 GB), 575X (4 GB), or 580X (8 GB). **Note:** Ollama on Intel macOS (`x86_64`) runs **CPU-only** and does not use AMD Metal/ROCm GPU acceleration. |
| **macOS Version** | `macOS 15.8.4` (Build `24H326`) | Sequoia |
| **Available Disk Space** | `398 GiB` free of `466 GiB` (`3%` used on `/`) | Ample space for models and SWE-bench Docker images |

---

## 2. Installed Software Inspection

| Software / Component | Status | Verified Details |
|---|---|---|
| **Xcode (Full IDE)** | **Not Installed** | `xcodebuild` reports active developer directory is Command Line Tools only |
| **Xcode Command Line Tools** | **Installed** | `/Library/Developer/CommandLineTools` (version `16.4.0.0.1.1747106510`) |
| **Docker Desktop** | **Installed (Not Configured / Not Running)** | `/Applications/Docker.app` present; bundled CLI is `Docker version 29.10.2, build 57d3ebd`, but `docker` is **not on `PATH`** |
| **Docker Daemon** | **Not Running** | `unix:///var/run/docker.sock: no such file or directory` |
| **Ollama** | **Not Installed** | `ollama` not on `PATH`; `/Applications/Ollama.app` absent |
| **Existing Ollama Models** | **None** | Ollama is not installed |
| **Python Runtime** | **Incomplete (Version Mismatch)** | Only system `/usr/bin/python3` (`Python 3.9.6`) is on `PATH`; `pyproject.toml` requires `requires-python = ">=3.12"` |
| **GraphLox Environment (`uv` / `.venv`)** | **Not Set Up** | `uv` and `brew` are not installed; no `.venv` or `venv` directory exists in `/Users/asifrec/Desktop/graphlox` |

---

## 3. 7B Model (`qwen2.5-coder:7b`, `Q4_K_M`, `num_ctx = 8192`) Feasibility Assessment

### 3.1 Memory Footprint Estimates

| Memory Component | Estimated Usage | Basis |
|---|---:|---|
| **Model Weights (`Q4_K_M`)** | `~4.68 GB` | `qwen2.5-coder:7b-instruct-q4_K_M` (7.6B parameters) |
| **KV Cache (`num_ctx = 8192`, FP16)** | `~0.47 GB` | Qwen2.5-7B GQA: 28 layers × 4 KV heads × 128 dim × 2 (K/V) × 2 bytes × 8192 tokens |
| **Runtime & Compute Buffers** | `~0.50–0.85 GB` | `llama.cpp` CPU scratch/graph buffers + Ollama server overhead |
| **Total Ollama Footprint** | **`~5.65–6.00 GB`** | Fits comfortably in 16 GB RAM (unlike the blocked 8 GB M2 host in Report 36) |
| **macOS Baseline Wired/Active** | `~3.50–5.00 GB` | Observed `~2.41 GiB` wired + OS/background services |
| **Remaining RAM (Docker Stopped)** | **`~5.00–6.85 GB`** | Safe headroom for single-process inference |

### 3.2 Sequential Operation with SWE-bench Docker

- **Concurrent Operation (Ollama + Docker Desktop simultaneously):** **Not recommended.** Docker Desktop's Linux VM typically reserves `4–8 GB` RAM; running both concurrently with a `~6 GB` Ollama process and macOS (`~4 GB`) will push total demand to `14–18 GB` and trigger swap thrashing.
- **Sequential Operation (Phase A: Ollama inference -> unload/stop Ollama -> Phase B: Docker SWE-bench test validation):** **Feasible.** With Ollama unloaded/stopped, Docker has `~8–10 GB` of clean RAM headroom, and with Docker stopped, Ollama has `~5–6.8 GB` headroom.

### 3.3 CPU-Only Inference Speed & Frozen Timeout Risk (Critical Bottleneck)

Because Ollama on Intel macOS (`x86_64`) executes **CPU-only** (no AMD GPU offload), performance is bounded by the i9-9900K's dual-channel DDR4-2666 memory bandwidth (`~30–35 GB/s` practical) and 8-core AVX2 compute:

- **Estimated Decode (Generation) Speed:** `~4–7 tokens/sec` (`30–35 GB/s ÷ 4.68 GB`).
- **Estimated Prefill (Prompt Evaluation) Speed:** `~15–30 tokens/sec`.
- **Projected Per-Episode Wall-Clock Time:**
  - At **`B = 1000`** (`~1,500` total input tokens + `300–800` output tokens): `~50–100s` prefill + `~50–160s` decode = **`~100–260 seconds`**.
  - At **`B = 4000`** (`~4,500–5,000` total input tokens + `300–800` output tokens): `~150–300s` prefill + `~50–160s` decode = **`~200–460 seconds`**.
- **Conflict with Frozen Protocol (`research/37` §4.1 & `research/36` §5):**
  - The frozen protocol mandates **`timeout_seconds = 180`** per coding episode, and under intent-to-treat analysis, **every timeout counts as `task_success = 0` and cannot be dropped**.
  - At `B = 4000`, CPU-only inference on the i9-9900K is projected to **routinely exceed `180s`**, introducing systematic timeout failures that would confound the `B = 4000` primary endpoint (`P1` and `P2`).
- **Projected Total Runtime for 640 Live Runs (`4 arms × 2 budgets × 80 tasks`):**
  - Even ignoring timeout failures, `640` episodes at `~3–5 minutes` average would require **`~32–53 hours`** of continuous 100% CPU utilization, plus additional time for sequential Docker SWE-bench validation.

---

## 4. Docker Readiness

| Check | Status | Details |
|---|---|---|
| **Docker Desktop Installed** | **PASS (Partial)** | `/Applications/Docker.app` (`29.10.2`) exists, but CLI is not symlinked into `PATH` |
| **Docker Daemon Running** | **FAIL** | Daemon is stopped (`/var/run/docker.sock` missing) |
| **Architecture Compatibility** | **PASS** | Native `x86_64` (`linux/amd64`) — directly compatible with official SWE-bench Docker images without emulation |
| **Available Disk Space** | **PASS** | `398 GiB` free — sufficient for SWE-bench repository/test images (typically `50–150 GiB` with periodic pruning) |

---

## 5. Frozen Research Requirements Verification

Verified directly against `research/37_phase_4_preregistered_experiment_protocol.md` and `research/36_phase_4_model_provisioning_report.md`:
- **Live Core Matrix:** `4 core arms {bm25_flat, aider_repomap_style, adco_v1_1, adco_v1_2_1} × 2 budgets {1000, 4000} × 80 tasks = 640` paired runs.
- **Frozen Model & Decoding:** `qwen2.5-coder:7b-instruct-q4_K_M`, `num_ctx = 8192`, `temperature = 0.0`, `top_p = 1.0`, `seed = 42`, `max_tokens = 2048`, `timeout_seconds = 180`.
- **Validation:** Official SWE-bench Docker container running exact `FAIL_TO_PASS` and `PASS_TO_PASS` suites.
- **Compliance:** No changes were made to the protocol, model requirements, algorithms, dataset, source code, or Git state.

---

## 6. PASS / FAIL / BLOCKED / UNKNOWN Checklist

| Category | Item | Verdict | Reason |
|---|---|---|---|
| Hardware | CPU (`Intel Core i9-9900K`, 8C/16T, `x86_64`) | **PASS** | Native `x86_64` for Docker; 8C/16T CPU |
| Hardware | RAM (`16 GB`) | **PASS** | Sufficient for 7B `Q4_K_M` (`~6 GB`) or Docker sequentially |
| Hardware | Disk Space (`398 GiB` free) | **PASS** | Ample space for 7B model (`~4.7 GB`) and SWE-bench images |
| Hardware | Exact GPU Sub-Model & VRAM | **UNKNOWN** | `SPDisplaysDataType` empty in sandbox; Polaris/Ellesmere detected, but unused by Ollama on Intel macOS |
| Software | Xcode Command Line Tools (`16.4`) | **PASS** | Installed at `/Library/Developer/CommandLineTools` |
| Software | Ollama & `qwen2.5-coder:7b` | **FAIL** | Ollama is not installed; no models present |
| Software | Docker CLI on `PATH` & Running Daemon | **FAIL** | `Docker.app` installed, but CLI not on `PATH` and daemon not running |
| Software | Python `>=3.12` & GraphLox `.venv` | **FAIL** | Only system Python `3.9.6` found; no `uv` or `.venv` |
| Feasibility | 7B `Q4_K_M` Memory Fit (Sequential with Docker) | **PASS** | `~5.65–6.00 GB` RSS leaves `~5–6.8 GB` free when Docker is stopped |
| Feasibility | 7B `Q4_K_M` CPU-Only Speed vs. Frozen `180s` Timeout | **BLOCKED** | Projected `200–460s` per episode at `B = 4000` risks systematic `timeout` (`task_success = 0`) failures |
| Overall | Ready to Execute Formal 640-Run Experiment Today | **BLOCKED** | Missing software stack + unverified/high-risk CPU-only timeout at `B = 4000` |

---

## 7. Final Recommendation

**Can this iMac support the formal 640-run experiment locally?**

- **For SWE-bench Docker Validation (`FAIL_TO_PASS` / `PASS_TO_PASS`):** **YES** — this `x86_64` iMac with `398 GiB` free disk and `16 GB` RAM is well-suited for native `linux/amd64` SWE-bench Docker validation once Docker Desktop is started and the Python `>=3.12` environment is set up.
- **For Local 7B (`qwen2.5-coder:7b` `Q4_K_M`) Inference:** **MEMORY-FEASIBLE, BUT HIGH RISK ON SPEED / TIMEOUT.** While `16 GB` RAM can hold `qwen2.5-coder:7b` (`~6 GB`) sequentially with Docker, **CPU-only inference on the Intel i9-9900K is likely too slow for the frozen `180s` per-episode timeout at `B = 4000`**.
- **Recommended Next Steps (Before Committing to 640 Local Runs):**
  1. Install Python `>=3.12` + `uv`, recreate the GraphLox `.venv`, start Docker Desktop (and add `/Applications/Docker.app/Contents/Resources/bin` to `PATH`), and install Ollama.
  2. Run a **single non-held-out timing benchmark** (`num_ctx = 8192`, `~4,500` prompt tokens, `512` output tokens) to measure exact prefill and decode `tok/s` on this i9-9900K.
  3. **Decision Gate:** If a `B = 4000` episode cannot reliably complete well under the frozen `180s` limit (e.g. `< 120s`), **do not** run the formal 640-run live inference on CPU-only i9-9900K — instead, use this iMac for **offline matrix + native `x86_64` SWE-bench Docker validation**, and run live inference on a GPU-accelerated host (`>= 16 GB` Apple Silicon / NVIDIA GPU) or a pinned commercial API model per `research/36` §5.
