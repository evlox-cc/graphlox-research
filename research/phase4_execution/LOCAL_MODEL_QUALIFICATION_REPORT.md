# GraphLox — Local Coding Model Qualification Report (Intel i9-9900K / 16 GB RAM / macOS)

**Date**: 2026-12-26  
**Host**: Intel iMac19,1 (`i9-9900K`, 8C/16T, 16 GB RAM, macOS 15.8.4, x86_64)  
**Inference Engine**: Ollama `0.40.26` (`http://127.0.0.1:11434`)  
**Frozen Harness**: GraphLox ADCO v1.2.1 @ 4,000-token budget, Spec 37 prompt & settings (`temperature=0.0`, `top_p=1.0`, `seed=42`, `num_ctx=8192`, `max_tokens=2048`, `timeout=180s`)  
**Qualification Outcome**: **`NO CANDIDATE QUALIFIED FOR FROZEN SPEC 37 PHASE 4 ON CPU-ONLY 16 GB IMAC`**

---

## 1. Phase 1 — Hardware & Runtime Audit

| Resource | Measured Value | Implication for Local Evaluation |
|---|---|---|
| CPU | Intel Core i9-9900K @ 3.60 GHz (8 physical / 16 logical cores, x86_64) | CPU-bound matrix multiply; ~36–52 tok/s prefill, ~6–8 tok/s decode |
| RAM | 16 GB (`17,179,869,184` B; idle ~7.0 GB active + ~2.2 GB wired) | ~6.8 GB available before macOS memory compression / swap |
| GPU / Metal | AMD Radeon Pro 575X (4 GB VRAM, Metal 2) | **Not used by Ollama**: `size_vram = 0.0 MB` (`100% CPU`, `llamacpp` runner) across all 5 models |
| Ollama | `/usr/local/bin/ollama`, version `0.40.26` | Active on `127.0.0.1:11434`; `keep_alive=0` used between runs |
| Docker | Daemon stopped (`unix:///Users/asifrec/.docker/run/docker.sock` unreachable) | 0 MB Docker RAM during qualification; container test execution unavailable (classified as infrastructure, not model failure) |
| Disk Space | `271 GiB` free before pulls → `254 GiB` free after pulling 4 candidates | ~17.4 GB consumed by 4 candidate models |

---

## 2. Phase 2 — Model Inventory (Installed & Verified)

| Model | Digest Prefix | Disk Size | Params | Quant | Native Ctx | Role |
|---|---|---:|---:|---|---:|---|
| `deepseek-coder:6.7b-instruct` | `ce298d984115` | 3.8 GB | 7B | `Q4_0` | 16,384 | Candidate 1 |
| `codegemma:7b-instruct` | `0c96700aaada` | 5.0 GB | **9B** | `Q4_0` | 8,192 | Candidate 2 |
| `starcoder2:7b` | `1550ab21b10d` | 4.0 GB | 7B | `Q4_0` | 16,384 | Candidate 3 |
| `granite-code:8b` | `36c3c3b9683b` | 4.6 GB | 8.1B | `Q4_0` | 128,000 | Candidate 4 |
| `qwen2.5-coder:7b` *(reference)* | `dae161e27b0e` | 4.7 GB | 7.6B | `Q4_K_M` | 32,768 | Historical Reference |

*Unsuitable models (e.g., DeepSeek Coder V2 Lite 16B) were NOT downloaded.*

---

## 3. Phase 3 — Smoke Test Results (`num_ctx=8192`)

### 3A. Short-Prompt Speed, Memory & Patch-Format Diagnostic (~180–211 input tokens, `num_predict=256`, `timeout=120s`)

Raw artifact: `research/phase4_execution/local_model_qualification/phase3b_short_smoke_results.json`

| Model | Load (s) | Wall (s) | In Toks | Out Toks | Prefill (tok/s) | Gen (tok/s) | `ollama ps` RAM (MB) | VRAM (MB) | Stop Reason | Patch Validation (`validate_unified_diff`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `deepseek-coder:6.7b-instruct` | 10.43 | 31.14 | 211 | 126 | 46.86 | **7.79** | 7,970.4 | 0.0 | `stop` | `truncated` (hunk mismatch) |
| `codegemma:7b-instruct` | 11.62 | 34.87 | 183 | 110 | 36.10 | 6.05 | **8,722.9** | 0.0 | `stop` | **`valid`** |
| `starcoder2:7b` | **4.06** | 41.05 | 106 | 256 | 43.04 | 7.42 | **4,665.6** | 0.0 | `length` | `malformed_headers` (base model) |
| `granite-code:8b` | 7.84 | **20.76** | 183 | 55 | 38.95 | 6.70 | 5,792.8 | 0.0 | `stop` | `malformed_headers` |
| `qwen2.5-coder:7b` *(ref)* | 8.37 | 21.31 | 169 | 70 | **51.71** | 7.25 | 5,217.1 | 0.0 | `stop` | `truncated` |

### 3B. Long-Context Smoke Test (~3,500 input tokens, `num_ctx=8192`, `num_predict=512`, `timeout=180s`)

Raw artifact: `research/phase4_execution/local_model_qualification/phase3_smoke_results.json`

| Model | Status | Wall (s) | Peak Ollama RSS (MB) | Outcome |
|---|---|---:|---:|---|
| `deepseek-coder:6.7b-instruct` | `error` (timeout) | 180.0 | 7,944.5 | Timed out during CPU prefill/decode |
| `codegemma:7b-instruct` | `error` (timeout) | 180.0 | 8,782.1 | Timed out during CPU prefill/decode |
| `starcoder2:7b` | `error` (timeout) | 180.0 | 4,727.7 | Timed out during CPU prefill/decode |
| `granite-code:8b` | `error` (timeout) | 180.0 | 5,855.4 | Timed out during CPU prefill/decode |

**Key Memory Finding**: At `num_ctx=8192`, `deepseek-coder:6.7b-instruct` (non-GQA MHA) consumes **7.97 GB RAM** and `codegemma:7b-instruct` (9B parameters) consumes **8.72 GB RAM** — both exceed available free memory on a 16 GB macOS host and will force heavy swap thrashing if Docker Desktop (4 GB container limit) is also running.

---

## 4. Phase 4 — Controlled 5-Task Qualification (Identical ADCO v1.2.1 @ 4K Contexts)

Five multi-repository tasks from the frozen Phase 4 manifest (`feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a`) were extracted once with frozen `adco_v1_2_1` at `token_budget=4000` so every candidate received byte-identical prompts:

1. `django__django-16256` (`django/django`, 3,923 context tokens, 2 files)
2. `sphinx-doc__sphinx-8551` (`sphinx-doc/sphinx`, 3,898 context tokens, 16 files)
3. `sympy__sympy-19783` (`sympy/sympy`, 3,888 context tokens, 15 files)
4. `pydata__xarray-3305` (`pydata/xarray`, 3,920 context tokens, 19 files)
5. `pylint-dev__pylint-8898` (`pylint-dev/pylint`, 3,912 context tokens, 16 files)

Raw artifact: `research/phase4_execution/local_model_qualification/phase4_qualification_results.json`  
Historical reference (read-only, untouched): `research/phase4_execution/live_runs/phase4_imac_qwen7b_640_p0_validated/records.jsonl`

### Aggregate Comparison (5 Identical Tasks, Spec 37 `timeout=180s`, `num_ctx=8192`)

| Model | Completed | Timed Out (`>180s`) | Valid Unified Diff | Clean `git apply` (Worktree/Docker) | Resolved (Tests Pass) | Mean Completed Latency (s) | Peak RAM @ 8K (GB) | Failure Origin |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `deepseek-coder:6.7b-instruct` | 0 / 5 | **5 / 5** | 0 / 5 | 0 / 5 | 0 / 5 *(not run)* | — | 7.97 | Timeout (CPU prefill+decode >180s) |
| `codegemma:7b-instruct` | 0 / 5 | **5 / 5** | 0 / 5 | 0 / 5 | 0 / 5 *(not run)* | — | 8.72 | Timeout (CPU prefill+decode >180s) |
| `starcoder2:7b` | 0 / 5 | **5 / 5** | 0 / 5 | 0 / 5 | 0 / 5 *(not run)* | — | 4.67 | Timeout (CPU prefill+decode >180s) |
| `granite-code:8b` | 0 / 5 | **5 / 5** | 0 / 5 | 0 / 5 | 0 / 5 *(not run)* | — | 5.79 | Timeout (CPU prefill+decode >180s) |
| `qwen2.5-coder:7b` *(historical ref)* | **3 / 5** | 2 / 5 | **2 / 5** | **1 / 5** | 0 / 5 *(Docker)* | 143.5 | 5.22 | 2 timeouts, 2 patch-apply/truncation, 1 test fail |

*Note: Docker was stopped during the 4-candidate qualification, which is recorded strictly as an infrastructure status (`docker_unavailable`). Because 20/20 candidate runs timed out at the Ollama inference step before producing any patch, Docker availability did not affect any candidate's 0/5 outcome. No statistical significance is claimed from this 5-task qualification.*

---

## 5. Root-Cause Diagnosis: Why All 4 Candidates Timed Out

1. **Zero GPU Offload on Intel Mac**: Ollama runs `100% CPU` (`0 MB VRAM`) on the Intel i9-9900K + AMD Radeon Pro 575X.
2. **CPU Prefill Bottleneck at 4K Context**: Each Phase 4 4K prompt totals ~4,500–5,350 tokens (system prompt + issue description + 3,900-token ADCO context). At `36.1–46.9 tok/s` CPU prefill plus `4–12s` model load (`keep_alive=0`), prefill alone consumes **~105–160 seconds**, leaving insufficient time before the frozen Spec 37 `180s` timeout to decode a unified diff at `6.0–7.8 tok/s`.
3. **Why `qwen2.5-coder:7b` Completed 3/5 Historically**: Its faster CPU prefill (`51.71 tok/s`, `Q4_K_M`, 5.22 GB RAM) saved ~20–50 seconds per task, barely finishing 3/5 tasks in `131–161s` — yet still timed out on 2/5 and resolved **0/5** (`0/640` across the full historical Phase 4 run).

---

## 6. Final Recommendation

1. **For Frozen Phase 4 (Spec 37, 80 tasks / 640 runs, 4K budget, 180s timeout)**:
   - **Recommend: DO NOT USE ANY OF THE FOUR LOCAL CANDIDATES** on this CPU-only 16 GB Intel iMac. All four had a **100% (5/5) timeout rate** and cannot complete the frozen 4K Spec 37 evaluation.
   - To obtain scientifically valid Phase 4 downstream resolution evidence without CPU timeout or 7B capability-floor confounding, run Phase 4 using either:
     - **A commercial frontier API model** (e.g., Claude Sonnet 4 or GPT-4.1) protected by GraphLox's `SpendingGuard` cap, **or**
     - **A GPU-accelerated host** (Apple Silicon unified memory with Metal GPU offload or NVIDIA CUDA GPU).
2. **Strict Ranking Among the 4 Non-Qwen Candidates (Only if a Local Short-Context <1.5K Non-Spec-37 Fallback Is Needed)**:
   - **#1 (Best Operational Fit on 16 GB RAM)**: **`granite-code:8b`** — manageable RAM (`5.79 GB` at 8K), clean instruction stopping, lowest wall-clock time on short prompts (`20.76s`), though its unified-diff formatting needed prompt-format work (`malformed_headers`).
   - **#2 (Best Short-Prompt Diff Formatting, Unsafe RAM)**: **`codegemma:7b-instruct`** — the *only* model to pass `validate_unified_diff` on the short smoke test, but its **9B size / `8.72 GB` RAM** and slowest CPU speed (`36.1 tok/s` prefill, `6.05 tok/s` gen) make it impractical alongside Docker on 16 GB RAM.
   - **#3**: **`deepseek-coder:6.7b-instruct`** — fastest non-Qwen decode (`7.79 tok/s`) and prefill (`46.86 tok/s`), but its non-GQA KV cache consumes **`7.97 GB` RAM** at 8K and produced truncated hunks.
   - **#4 (Disqualified)**: **`starcoder2:7b`** — base completion model (not instruction-tuned), failed to stop (`done_reason="length"`), malformed diff headers.
3. **Overall Local Reference**: Existing **`qwen2.5-coder:7b`** (`51.71 tok/s` prefill, `5.22 GB` RAM) outperformed all four non-Qwen candidates on this iMac's CPU, yet was already proven below the SWE-bench capability floor (`0/640` resolved).
