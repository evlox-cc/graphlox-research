# Stage 05 — Model Cold-Cache Latency & Determinism Qualification

> **Timestamp:** `2026-12-21T20:12:11+0530` to `2026-12-21T20:16:05+0530`  
> **Stage:** 05 — Model Cold-Cache Latency and Determinism  
> **Status / Verdict:** **`PASS (With Cold-Cache Enforcement Caveat in `OllamaLocalProvider`)`**

## 1. Test Configuration

- **Inference Path:** Exact GraphLox `OllamaLocalProvider("qwen2.5-coder:7b")` -> `http://127.0.0.1:11434/api/chat` (`FROZEN_PHASE_4_SYSTEM_PROMPT`).
- **Model:** `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`, `5.5 GB` loaded, `100% CPU`, `CONTEXT: 8192`).
- **Frozen Decoding Settings:** `temperature=0.0`, `top_p=1.0`, `seed=42`, `num_ctx=8192`, `max_tokens=2048`, `timeout_seconds=180.0`.
- **Prompt:** Synthetic non-held-out Python billing codebase context + issue (`3,781` prompt tokens, representative of `B = 4000` single-turn episodes).
- **Cold-Cache Enforcement:** Executed `ollama stop qwen2.5-coder:7b` + 2s pause and verified `ollama ps` was empty before **both** Trial 1 and Trial 2.

## 2. Independent Cold Trial Results

| Metric | Trial 1 (Cold) | Trial 2 (Cold) |
|---|---:|---:|
| **Pre-Call `ollama ps`** | Empty (unloaded) | Empty (unloaded) |
| **Post-Call `ollama ps`** | `5.5 GB`, `100% CPU`, `CONTEXT: 8192` | `5.5 GB`, `100% CPU`, `CONTEXT: 8192` |
| **Prompt Tokens (`input_tokens`)** | `3,781` | `3,781` |
| **Output Tokens (`output_tokens`)** | `129` | `129` |
| **Wall / Provider Latency** | `117.28 s` (`117,283.7 ms`) | `112.23 s` (`112,227.1 ms`) |
| **Below Frozen `180 s` Timeout?** | **YES** (`62.72 s` margin) | **YES** (`67.77 s` margin) |
| **Completion Reason (`done_reason`)** | `stop` | `stop` |
| **Billing** | `$0.00` (`local_ollama_zero_billing`) | `$0.00` (`local_ollama_zero_billing`) |
| **Output Length** | `440` chars (valid unified `diff`) | `440` chars (valid unified `diff`) |
| **Output SHA-256** | `ba2fa6019689e4461f8ecaa6bbb76a3cf7f0e2c49b8a2034f14f72a4f049616b` | `ba2fa6019689e4461f8ecaa6bbb76a3cf7f0e2c49b8a2034f14f72a4f049616b` |

- **Independent Cold-Cache Bit-Exact Equality:** **`True`** (`Trial 1 == Trial 2`).

## 3. Critical Code Observation (No Source Edits Made)

- `OllamaLocalProvider.generate()` (`src/graphlox/live_eval/providers.py`) does **not** currently pass `"keep_alive": 0` in the `/api/chat` payload; Ollama keeps the model and KV cache resident for `4–5` minutes by default.
- To guarantee the frozen protocol's **cold KV cache between independent single-turn tasks** (`research/37` §4.1), either `keep_alive: 0` must be added (via Approval Gate A) or `ollama stop qwen2.5-coder:7b` must be invoked between tasks.
- **Latency Risk Note:** At `~3,781` prompt tokens + `129` output tokens, cold latency is `112–117 s`. Tasks at `B = 4000` requiring `> 400` output tokens (`~5.5–6.9 tok/s` decode -> `> 60–75 s`) can approach or exceed the frozen `180 s` timeout and will be logged honestly as `run_status="timeout"` (`task_success = 0`) per protocol.
