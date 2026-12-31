# Phase 4 iMac Local Environment Setup Report

> **Date:** 2026-12-21  
> **Host:** `iMac19,1` (Intel Core i9-9900K, 16 GB RAM, `x86_64`, macOS 15.8.4)  
> **Project Directory:** `/Users/asifrec/Desktop/graphlox`  
> **Frozen Protocol:** `research/37_phase_4_preregistered_experiment_protocol.md`  
> **Overall Recommendation:** **`NOT READY`** *(Ollama + `qwen2.5-coder:7b` `Q4_K_M` at `num_ctx=8192` and Docker `hello-world` succeeded, but the GraphLox CLI failed with a pre-existing `IndentationError` in `src/graphlox/graph/oop_resolver.py` line 1, `docker` is not on the default `PATH`, and measured CPU-only speeds put `B = 4000` episodes right at the frozen `180s` timeout boundary.)*

---

## 1. Hardware Specifications

| Component | Verified Value |
|---|---|
| **Model Identifier** | `iMac19,1` (2019 27-inch iMac) |
| **CPU** | `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz` (9th Gen, 8 physical cores / 16 logical threads, `x86_64`) |
| **Total RAM** | `16 GB` (`17,179,869,184` bytes / `16.0 GiB`) |
| **macOS Version** | `macOS 15.8.4` (Build `24H326`) |
| **GPU** | AMD Radeon Polaris / Ellesmere (`AMDRadeonX4000_AMDEllesmereGraphicsAccelerator`); exact sub-model & VRAM `UNKNOWN` (`system_profiler SPDisplaysDataType` returned no output in this shell). Ollama runs **`100% CPU`** on Intel macOS. |
| **Available Disk Space (Post-Setup)** | `390 GiB` free of `466 GiB` (`3%` used on `/`) |

---

## 2. Ollama Installation Status

- **Binary:** `/usr/local/bin/ollama` (`/Applications/Ollama.app` installed)
- **Version:** `0.40.25`
- **Daemon Status:** Running locally at `http://127.0.0.1:11434` (`{"version":"0.40.25"}`)

---

## 3. Qwen Model & Digest

Verified via `ollama list` and `ollama show qwen2.5-coder:7b`:

- **Exact Model Name:** `qwen2.5-coder:7b`
- **Model Digest (ID):** `dae161e27b0e`
- **Architecture:** `qwen2` (`7.6B` parameters, native context length `32768`, embedding length `3584`)

---

## 4. Quantization & Model Size

- **Quantization:** `Q4_K_M`
- **Disk Size (`ollama list`):** `4.7 GB`
- **Loaded Runtime Footprint (`ollama ps` at `num_ctx = 8192`):** `5.5 GB` (`100% CPU`, runner `llamacpp`, `CONTEXT: 8192`)

---

## 5. Docker Status & `hello-world` Result

- **Installation:** `/Applications/Docker.app` (`Docker version 29.10.2, build 57d3ebd`)
- **Daemon Status:** Started and verified (`ServerVersion: 29.10.2`, `Architecture: x86_64`, `OSType: linux`, VM `MemTotal: 8,320,884,736` bytes / `~7.75 GiB`)
- **PATH Caveat:** `/Applications/Docker.app/Contents/Resources/bin` is **not** on the default shell `PATH`. Running `docker` without prepending that directory fails to find `docker` and `docker-credential-desktop`.
- **`hello-world` Test:** **PASSED** when invoked with `PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker run --rm hello-world` (pulled `hello-world:latest` `amd64`, digest `sha256:8c1bdbe92e92a6c632bd8ece95b3547a40c7607df1e44fd91f649a030a4abdd1`, printed `Hello from Docker!`).
- **SWE-bench Images:** None pulled.

---

## 6. Python Environment Status

- **Tooling Installed:** `uv 0.14.0` installed to `/Users/asifrec/.local/bin/uv`.
- **Virtual Environment:** Created `.venv` via `uv sync --frozen --python 3.12` using `CPython 3.12.16`.
- **Dependencies Installed (11 packages):** `graphlox==0.1.0` (editable), `networkx==3.7`, `tiktoken==0.14.0`, `tree-sitter==0.27.0`, `tree-sitter-python==0.25.0`, `requests==2.34.2`, `regex==2026.12.10`, `urllib3==2.8.0`, `certifi==2026.11.20`, `charset-normalizer==3.5.3`, `idna==3.22`.
- **GraphLox CLI Verification (`.venv/bin/graphlox --help`):** **FAILED** with a pre-existing syntax error in the repository:
  ```text
  File "/Users/asifrec/Desktop/graphlox/src/graphlox/graph/oop_resolver.py", line 1
      """Conservative object-oriented dependency resolution for Python CodeGraphs (Phase 2.2).
  IndentationError: unexpected indent
  ```
  *(Source code was NOT modified per safety restrictions.)*

---

## 7. Smoke-Test Result & Latency

Executed purely locally against `http://127.0.0.1:11434/api/generate` (zero external/paid API calls) with prompt:
> *"Write a Python function that returns the second-largest unique integer in a list. Include a short explanation and a test."*

| Metric | Measured Value |
|---|---|
| **Status** | **PASS** (`done: True`, `done_reason: stop`) |
| **Wall-Clock Latency** | `49.37 s` (`total_duration: 49.33 s`, including `8.83 s` cold load) |
| **Input Tokens (`prompt_eval_count`)** | `52` tokens (`1.33 s` -> **`39.22 tok/s`** prefill) |
| **Output Tokens (`eval_count`)** | `270` tokens (`39.16 s` -> **`6.90 tok/s`** decode) |
| **Output Validity** | Valid `second_largest(lst)` implementation using `sorted(set(lst), reverse=True)`, handles `< 2` unique elements (`None`), includes concise explanation and 4 test cases |

---

## 8. Inference Settings Compatibility

| Frozen Parameter | Passed Value | Status | Verification Notes |
|---|---|---|---|
| `temperature` | `0.0` | **PASS (Accepted)** | Accepted by `/api/generate` without error |
| `top_p` | `1.0` | **PASS (Accepted)** | Accepted by `/api/generate` without error |
| `seed` | `42` | **PASS (Accepted)** | Accepted by `/api/generate` without error |
| `num_ctx` | `8192` | **PASS (Verified)** | Confirmed active in `ollama ps` (`CONTEXT: 8192`, `5.5 GB` RSS) |
| `num_predict` (max output tokens) | `2048` | **PASS (Accepted)** | Accepted by `/api/generate` without error |
| **Bit-Exact Determinism Across Repeats** | — | **UNKNOWN** | Not yet verified via repeated identical runs |

> **Latency Advisory for `B = 4000`:** At the measured `39.22 tok/s` prefill and `6.90 tok/s` decode, a `~4,500`-token prompt (`~115 s` prefill) plus `500` output tokens (`~72 s` decode) projects to **`~187 s`**, right at the frozen `timeout_seconds = 180` ceiling.

---

## 9. Memory & Disk Usage

- **Disk Space:** `390 GiB` free of `466 GiB` (`7 GiB` consumed by `qwen2.5-coder:7b`, `uv` + `CPython 3.12.16` + `.venv`, and `hello-world`).
- **Memory (`vm_stat` with `qwen2.5-coder:7b` loaded at `num_ctx = 8192`):**
  - Wired: `~2.65 GiB` (`694,529` pages)
  - Active: `~5.42 GiB` (`1,421,432` pages)
  - Inactive: `~5.36 GiB` (`1,405,667` pages)
  - Throttled: `0` pages
  - Ollama model footprint: `5.5 GB` (`100% CPU`)
- **Sequential Operation Note:** Docker Desktop VM is configured for `~7.75 GiB` RAM. Run Ollama inference and SWE-bench Docker validation **sequentially** (stop/unload one before running the other) to avoid swapping on `16 GB` RAM.

---

## 10. Section-by-Section Status Summary

| Section | Verdict | Summary |
|---|---|---|
| 1. Hardware Specifications | **PASS** | `i9-9900K`, `16 GB` RAM, `x86_64`, `390 GiB` free disk (`GPU` sub-model `UNKNOWN`, unused by Ollama) |
| 2. Ollama Installation | **PASS** | `Ollama 0.40.25` installed and running locally |
| 3. Qwen Model & Digest | **PASS** | `qwen2.5-coder:7b` (`dae161e27b0e`) pulled and listed |
| 4. Quantization & Size | **PASS** | `Q4_K_M`, `4.7 GB` on disk, `5.5 GB` loaded at `num_ctx=8192` |
| 5. Docker & `hello-world` | **PASS** | Daemon running (`29.10.2`, `x86_64/linux`), `hello-world` succeeded (requires Docker `bin` on `PATH`) |
| 6. Python & GraphLox CLI | **FAIL** | `.venv` (`Python 3.12.16`) installed, but `graphlox --help` fails on pre-existing `IndentationError` in `oop_resolver.py:1` |
| 7. Smoke Test & Latency | **PASS** | Valid response in `49.37 s` (`39.22 tok/s` prefill, `6.90 tok/s` decode) |
| 8. Inference Settings Compatibility | **PASS (Partial)** | All 5 parameters accepted and `num_ctx=8192` verified; repeat determinism `UNKNOWN` |
| 9. Memory & Disk Usage | **PASS** | `390 GiB` free disk; `5.5 GB` loaded with `0` throttled pages |

---

## 11. Recommendation

**Verdict: `NOT READY`**

The local inference stack (`Ollama 0.40.25` + `qwen2.5-coder:7b` `Q4_K_M` at `num_ctx=8192`) and Docker Desktop (`29.10.2`, `x86_64/linux`) are functional, **but** the environment is **not yet ready for Phase 4 provisioning** until:
1. The pre-existing `IndentationError` on line 1 of `src/graphlox/graph/oop_resolver.py` is resolved so `.venv/bin/graphlox` runs cleanly.
2. `/Applications/Docker.app/Contents/Resources/bin` is added to the shell `PATH`.
3. A `~4,500`-token (`B = 4000`) prompt timing check and 2-run determinism check are performed to confirm episodes complete reliably under the frozen `180s` timeout.
