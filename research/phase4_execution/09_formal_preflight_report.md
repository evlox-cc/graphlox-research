# Stage 09 — Formal Preflight & Dry-Run Report (STOP GATE BEFORE STAGE 10)

> **Timestamp:** `2026-12-21T20:18:00+0530`  
> **Stage:** 09 — Formal Preflight and Dry-Run  
> **Status / Verdict:** **`BLOCKED FOR IMMEDIATE STAGE 10 LAUNCH`** *(Infrastructure, code, tests, model, and protocol integrity are `PASS`, but `80/80` local repository snapshots and `80` official SWE-bench Docker images are not yet provisioned, and `OllamaLocalProvider` needs explicit cold-KV-cache enforcement between tasks.)*

---

## 1. Stage 01–08 Evidence Summary

| Stage | Title | Verdict | Artifact |
|---|---|---|---|
| 01 | iMac Hardware & OS Audit | **PASS** (`GPU` sub-model `UNKNOWN`, unused) | `01_imac_hardware_audit.md` |
| 02 | Ollama & Qwen Verification | **PASS** | `02_ollama_qwen_verification.md` |
| 03 | Docker & SWE-bench Readiness | **PASS** (`PATH` fixed & verified in new shell) | `03_docker_swebench_readiness.md` |
| 04 | Python & GraphLox Code Readiness | **PASS** (`oop_resolver.py` fixed; `140/140` tests pass) | `04_graphlox_code_readiness.md` |
| 05 | Cold-Cache Latency & Determinism | **PASS** (`112–117s < 180s`; `bit_exact_equal=True`) | `05_model_qualification.md` |
| 06 | Resource & Workload Scheduling | **PASS** (Sequential `max_concurrency=1` required) | `06_resource_qualification.md` |
| 07 | Protocol & Dataset Integrity | **PASS** (SHA-256 bit-exact; `0` leakage) | `07_protocol_dataset_integrity.md` |
| 08 | Retrieval Arms Verification | **PASS** (`8/8` synthetic cells budget-compliant, `0` leakage) | `08_retrieval_arm_verification.md` |

---

## 2. Exact Frozen Primary Matrix & Hashes

- **Protocol File:** `research/37_phase_4_preregistered_experiment_protocol.md`  
  `SHA-256`: `28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8`
- **Dataset Manifest:** `research/datasets/phase_4_dataset_manifest.json`  
  `SHA-256`: `feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a`
- **Primary Matrix:** `4 core arms {bm25_flat, aider_repomap_style, adco_v1_1, adco_v1_2_1} × 2 budgets {1000, 4000} × 80 held-out tasks = 640` paired cells (`640` unique run IDs verified via `build_paired_schedule(..., seed=42)`).
- **First 4 Scheduled Cells (`seed=42`):**
  1. `pydata__xarray-6938` | `adco_v1_1` | `B=1000`
  2. `pydata__xarray-6938` | `adco_v1_2_1` | `B=1000`
  3. `pydata__xarray-6938` | `bm25_flat` | `B=1000`
  4. `pydata__xarray-6938` | `aider_repomap_style` | `B=1000`
- **Model & Frozen Decoding:** `ollama / qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`), `temperature=0.0`, `top_p=1.0`, `seed=42`, `num_ctx=8192`, `max_tokens=2048`, `timeout_seconds=180.0`, billing `$0.00` (`local_ollama_zero_billing`).
- **Held-Out Execution Count to Date:** **`0 / 640`** (`completed_runs_existing = 0`).

---

## 3. Remaining Blockers Before Stage 10 Launch

| Blocker ID | Severity | Description | Required Action |
|---|---|---|---|
| **BLK-003** | **HIGH** | `graphlox eval preflight` reports `snapshots: 80/80 local checkouts missing` (`ready_for_live_execution: false`). | Provision and hash-verify the 80 frozen git snapshots across the 12 repositories. |
| **BLK-004** | **HIGH** | Official `linux/amd64` SWE-bench Docker images (`swebench/sweb.eval.x86_64.<id>:latest`) are not yet pulled (`0 / 80`). | Pull required SWE-bench images (either upfront or staged per-repo with disk monitoring; `390 GiB` free). |
| **BLK-005** | **MEDIUM** | `OllamaLocalProvider.generate()` does not pass `"keep_alive": 0`, so Ollama keeps the KV cache warm for 4–5 minutes across consecutive calls AND retains `5.5 GB` RAM during Docker test execution. | Approve a minimal 1-line addition (`"keep_alive": 0`) in `src/graphlox/live_eval/providers.py` (Approval Gate A) to simultaneously enforce the protocol's cold-KV-cache requirement and free `5.5 GB` RAM before each Docker container run. |

---

## 4. Resource Plan, Risks & Estimated Duration

- **Concurrency:** `max_concurrency = 1` (sequential inference -> unload model -> Docker validation).
- **Docker VM Memory:** Currently `7.75 GiB`; recommend lowering to `5–6 GiB` in Docker Desktop settings to reduce swapouts on `16 GB` RAM.
- **Timeout Risk:** Cold `B = 4000` episodes with concise diffs complete in `~112–117 s` (`< 180 s`), but episodes generating `> 400` output tokens may hit the frozen `180 s` timeout (counted honestly as `run_status="timeout"`, `task_success=0` per intent-to-treat).
- **Estimated Wall-Clock Duration (`640` runs):** `~18–33 hours` (atomic JSONL checkpointing enables safe resume).
- **Estimated Disk Usage:** `~70–165 GiB` (`> 220 GiB` reserve remaining from `390 GiB` free).

---

## 5. Stage 09 Gate Decision

**STOPPED — DO NOT LAUNCH STAGE 10.**  
Awaiting explicit user approval on:
1. Provisioning the `80` held-out repo snapshots (`BLK-003`) and pulling official SWE-bench Docker images (`BLK-004`).
2. Whether to add `"keep_alive": 0` to `OllamaLocalProvider.generate()` (`BLK-005`, Approval Gate A).
3. Explicit authorization to launch the formal **640-run Stage 10 experiment** once `BLK-003`–`BLK-005` are resolved.
