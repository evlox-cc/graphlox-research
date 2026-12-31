# GraphLox Research Benchmark — Phase 1 Preflight Report

**Date**: 2026-12-27  
**Experiment Directory**: `experiments/research_benchmark/`  
**Machine-Readable Environment Report**: `experiments/research_benchmark/environment/environment_report.json`  
**Protected Checksums Record**: `experiments/research_benchmark/environment/protected_checksums.json`

---

## 1. Hardware Details

- **OS**: macOS `15.8.4` (`Build 24H326`)
- **Architecture / Platform**: `x86_64` (Intel iMac, non-Apple Silicon)
- **CPU**: `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz` (`8` physical cores / `16` logical cores)
- **RAM**: `16.0 GB` (`17,179,869,184` bytes)
- **Free Disk Space**: `251 GiB` available on `/`
- **GPU**: `Radeon Pro 575X` (`4 GB` VRAM, Metal 2 — Ollama uses CPU inference on Intel x86_64)
- **Python / Git / SQLite / Docker**: `.venv` Python `3.12.16` (system `3.9.6`), Git `2.39.5`, SQLite `3.55.0`, Docker `29.10.2` (daemon running)

---

## 2. Ollama Installation & Available Models

- **Binary**: `/usr/local/bin/ollama` (`ollama version 0.40.26`)
- **Service Status**: **RUNNING** at `http://127.0.0.1:11434`

| Model | Digest (prefix) | Size | Quantization | Context Length |
|---|---|---:|---|---:|
| **`qwen2.5-coder:7b`** *(selected)* | `dae161e27b0e` | `4.68 GB` | `Q4_K_M` | `32,768` |
| `deepseek-coder:6.7b-instruct` | `ce298d984115` | `3.83 GB` | `Q4_0` | `16,384` |
| `codegemma:7b-instruct` | `0c96700aaada` | `5.01 GB` | `Q4_0` | `8,192` |
| `starcoder2:7b` | `1550ab21b10d` | `4.04 GB` | `Q4_0` | `16,384` |
| `granite-code:8b` | `36c3c3b9683b` | `4.59 GB` | `Q4_0` | `128,000` |

### Selected Model & Justification
- **Model**: `qwen2.5-coder:7b` (`digest: dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, `7.6B`, `Q4_K_M`).
- **Justification**: Already installed locally (zero download needed), matches the preferred initial model in the benchmark specification, supports `32K` context (`Q4_K_M` fits comfortably within 16 GB RAM), and provides direct continuity with prior GraphLox local qualification baselines.

---

## 3. Repository & Protected Checksums Status

- **Branch / HEAD**: `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`
- **Product Engine**: `v2.6.0-repo-intel`, Context Contract `2.6.0`, SQLite `sqlite-v1` storage, `221 / 221` offline tests passing.
- **Protected Checksums**: **11 / 11 EXACT MATCH** (verified and archived in `environment/protected_checksums.json`).

---

## 4. Benchmark Dataset & 10 Deterministic Django Tasks

- **Dataset Source**: `research/datasets/phase_4_dataset_manifest.json` (SWE-bench Verified held-out manifest; `32` Django tasks with local git snapshots in `/Users/asifrec/phase4_swebench_snapshots/` and `32` pre-pulled SWE-bench Docker images).
- **Selection Rule**: First 10 Django tasks in ascending lexicographical `task_id` order (100% deterministic, zero cherry-picking, blind to GraphLox performance).

| # | Task ID | Base Commit | Snapshot Verified | Docker Image Local | Gold Files | Gold Symbols | F2P Tests | Difficulty |
|---:|---|---|:---:|:---:|---:|---:|---:|---|
| 1 | `django__django-10554` | `14d026cccb` | Yes | Yes | 2 | 4 | 2 | 1-4 hours |
| 2 | `django__django-11138` | `c84b91b760` | Yes | Yes | 4 | 12 | 1 | 1-4 hours |
| 3 | `django__django-11333` | `55b68de643` | Yes | Yes | 2 | 3 | 1 | 15 min - 1 hr |
| 4 | `django__django-11400` | `1f8382d34d` | Yes | Yes | 3 | 5 | 6 | 1-4 hours |
| 5 | `django__django-11532` | `a5308514fb` | Yes | Yes | 5 | 8 | 1 | 15 min - 1 hr |
| 6 | `django__django-11734` | `9998912ce0` | Yes | Yes | 3 | 5 | 1 | 15 min - 1 hr |
| 7 | `django__django-11885` | `04ac9b45a3` | Yes | Yes | 2 | 8 | 1 | 1-4 hours |
| 8 | `django__django-12155` | `e8fcaad5c4` | Yes | Yes | 2 | 4 | 1 | 15 min - 1 hr |
| 9 | `django__django-12325` | `29c126bb34` | Yes | Yes | 2 | 2 | 2 | 1-4 hours |
| 10 | `django__django-12406` | `335c9c94ac` | Yes | Yes | 2 | 2 | 3 | 15 min - 1 hr |

---

## 5. Identified Blockers & Execution Risks

- **Retrieval-Only Pilot (Phase 5)**: **NO BLOCKERS** — all 10 local snapshots, SQLite storage, and `TiktokenTokenizer` are ready.
- **Model-Assisted Execution (Phase 6 Risk)**: Intel x86_64 CPU-only inference for `qwen2.5-coder:7b` at `4K–8K` context is slow (~2–5 min/call on CPU); therefore Phase 1 validates 1 task end-to-end and runs the complete 10-task × 2-condition × 5-budget (`100`-run) retrieval-only pilot first, then pauses for review before launching 20 full CPU-bound patch-generation runs.
