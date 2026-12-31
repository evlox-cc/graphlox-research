# Stage 06 — Resource & Workload Scheduling Qualification

> **Timestamp:** `2026-12-21T20:16:05+0530`  
> **Stage:** 06 — Resource and Workload Scheduling  
> **Status / Verdict:** **`PASS (Sequential Scheduling Mandatory)`**

## 1. Observed Memory & Swap Pressure (Before vs. After Stage 05 Cold Trials)

During Stage 05, Docker Desktop (`~7.75 GiB` VM cap, idle) was running concurrently with Ollama (`qwen2.5-coder:7b`, `5.5 GB` RSS at `num_ctx=8192`, `100% CPU`):

| Metric | Before Stage 05 (`20:12:11+0530`) | After Stage 05 (`20:16:05+0530`) | Delta |
|---|---:|---:|---:|
| **Pages Free** | `714,841` (`~2.73 GiB`) | `12,099` (`~0.05 GiB`) | `-2.68 GiB` |
| **Pages Active** | `886,494` (`~3.38 GiB`) | `1,523,740` (`~5.81 GiB`) | `+2.43 GiB` |
| **Pages Wired** | `685,422` (`~2.61 GiB`) | `679,074` (`~2.59 GiB`) | `-0.02 GiB` |
| **Pages Throttled** | `0` | `0` | `0` |
| **Swapins** | `51,381` | `76,106` | `+24,725` pages (`~96.6 MiB`) |
| **Swapouts** | `255,985` | `561,142` | **`+305,157` pages (`~1.16 GiB`)** |

## 2. Scheduling & Concurrency Recommendation

- **Empirical Finding:** Even with Docker idle, loading `5.5 GB` Ollama alongside Docker Desktop's `7.75 GiB` VM triggered **`~1.16 GiB` of swapouts** on `16 GB` RAM.
- **Recommended Safe Policy (Protocol-Preserving):**
  1. Run with `max_concurrency = 1` (single-threaded sequential execution — preserves exact deterministic `seed=42` paired schedule order).
  2. Unload Ollama (`keep_alive: 0` or `ollama stop qwen2.5-coder:7b`) **immediately after each inference call and before Docker container validation** (which simultaneously enforces the frozen cold-KV-cache policy AND frees `5.5 GB` RAM for the SWE-bench container!).
  3. Reduce Docker Desktop VM memory limit from `7.75 GiB` to `5–6 GiB` (sufficient for `SubprocessDockerRunner`'s `--memory 4g` container limit) to minimize host swap pressure.
  4. Avoid heavy unrelated workloads on this iMac during Stage 10.

## 3. Storage & Runtime Estimates

- **Available Disk:** `390 GiB` free on `/`.
- **Estimated Storage Needed:**
  - `80` checked-out git snapshots (12 repos, shared clones/worktrees): `~5–15 GiB`
  - Official `linux/amd64` SWE-bench Docker images (`80` tasks, shared base layers): `~60–150 GiB` (or `< 40 GiB` with per-repo image pruning after validation)
  - Raw prompts, responses, patches, test logs, ledger: `< 2 GiB`
  - **Reserve Headroom:** `> 220 GiB` free remaining.
- **Estimated Stage 10 Wall-Clock Runtime (`640` cells, `max_concurrency=1`):**
  - `320` cells at `B = 1000` (`~45–75 s` inference + `~20–60 s` Docker): `~6–12 hours`
  - `320` cells at `B = 4000` (`~110–180 s` inference + `~20–60 s` Docker): `~12–21 hours`
  - **Total Estimated Duration:** **`~18–33 hours`** (checkpointed per run for safe resume).
