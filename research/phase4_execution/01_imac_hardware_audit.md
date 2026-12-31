# Stage 01 — iMac Hardware & OS Audit

> **Timestamp:** `2026-12-21T20:08:08+0530`  
> **Stage:** 01 — Hardware and OS Audit  
> **Status / Verdict:** **`PASS`** *(GPU exact sub-model/VRAM `UNKNOWN` due to sandbox restriction on `SPDisplaysDataType`; unused by Ollama on Intel macOS)*

## 1. Verified Hardware & OS Specifications

All values below were verified directly via read-only commands (`sysctl`, `uname`, `sw_vers`, `df`, `memory_pressure`, `vm_stat`, `xcode-select`):

| Component | Verified Value | Verdict |
|---|---|---|
| **Mac Model** | `iMac19,1` | **PASS** |
| **CPU** | `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz` | **PASS** |
| **Architecture** | `x86_64` | **PASS** |
| **Cores / Threads** | `8` physical cores / `16` logical threads | **PASS** |
| **Physical RAM** | `16 GB` (`17,179,869,184` bytes / `4,194,304` pages × 4096 B) | **PASS** |
| **macOS Version** | `macOS 15.8.4` (Build `24H326`) | **PASS** |
| **GPU & VRAM** | `AMDRadeonX4000_AMDEllesmereGraphicsAccelerator` detected in IORegistry; exact Radeon Pro sub-model & VRAM **`UNKNOWN`** (`system_profiler SPDisplaysDataType` empty in sandbox) | **UNKNOWN** |
| **Disk Capacity / Free** | `466 GiB` total, `10 GiB` used, **`390 GiB` available** (`3%` capacity on `/dev/disk1s4s1` mounted at `/`) | **PASS** |
| **Xcode Command Line Tools** | `/Library/Developer/CommandLineTools` (`16.4.0.0.1.1747106510`) | **PASS** |
| **Shell & PATH** | `/bin/zsh`; `/Users/asifrec/.docker/bin` in `~/.zprofile` (login shells), missing from `~/.zshrc` (non-login shells) | **PASS (Caveat)** |
| **Python / uv / Ollama / Docker** | `CPython 3.12.16` (`.venv`), `uv 0.14.0`, `Ollama 0.40.25`, `Docker 29.10.2` (daemon running) | **PASS** |

## 2. Memory Pressure & Swap Baseline (`2026-12-21T20:08:08+0530`)

- `Pages free`: `1,283,015` (`~4.89 GiB`)
- `Pages active`: `555,989` (`~2.12 GiB`)
- `Pages inactive`: `1,156,470` (`~4.41 GiB`)
- `Pages wired down`: `677,095` (`~2.58 GiB`)
- `Pages throttled`: `0`
- `Swapins`: `46,644` | `Swapouts`: `255,985`

## 3. Implications for Phase 4

- **Native `x86_64`:** Ideal for official `linux/amd64` SWE-bench Docker images (no emulation overhead).
- **16 GB RAM & CPU-Only Inference:** Sufficient for `qwen2.5-coder:7b` (`Q4_K_M`, `~5.5 GB` loaded at `num_ctx=8192`) and Docker validation, preferably scheduled sequentially during active container test execution.
- **390 GiB Free Disk:** Ample headroom for SWE-bench images, snapshots, and raw experiment artifacts.
