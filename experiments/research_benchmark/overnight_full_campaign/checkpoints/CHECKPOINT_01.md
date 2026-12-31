# GraphLox Overnight Campaign — Checkpoint 01 (`ollama_dev_10`)

**Campaign ID**: `graphlox_overnight_20261228` | **Timestamp**: 2026-12-28  
**Checkpoint Scope**: 10 stratified Development tasks (`10` distinct repositories) × `3` retrieval conditions (`A_bm25_baseline`, `C_graphlox_v27`, `D_graphlox_v28`) = **`30` local Ollama model runs** with official SWE-bench `test_patch` Docker verification  
**Integrity Status**: **`11 / 11` protected checksums MATCH** | **`3 / 3` frozen v2.8 candidate checksums MATCH**

## 1. Execution Summary

- **Model**: `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`)
- **Verified Warmup**: `15.08 s` (`/api/ps` verified, `keep_alive = 30m`, excluded from generation latency)
- **Context Budget**: `2,000` tokens (identical system prompt, `temperature = 0.0`, `top_p = 1.0`, `seed = 42`, `num_ctx = 4096`, `num_predict = 1024`)
- **Total Wall-Clock Duration**: `2,892.16 s` (`48.2` min)
- **OpenRouter Paid Spend**: **\$0.000003** campaign / **\$0.000079** cumulative (paid inference halted at HTTP 402 billing block)

## 2. Metrics at Checkpoint 01

| Condition | Tasks | File Recall | File F1 | Symbol Recall | Extracted | Valid Diffs | Applied | Docker `test_patch` Run | Official `fail_to_pass` Resolved | Mean Gen Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_bm25_baseline` | 10 | 23.33% | 0.2233 | 13.25% | 10/10 | 7/10 | 1/10 | 1/10 | **0/10** | 102.8 s |
| `C_graphlox_v27` | 10 | 30.83% | 0.2419 | 13.93% | 10/10 | 5/10 | 1/10 | 1/10 | **0/10** | 93.4 s |
| `D_graphlox_v28` | 10 | **45.83%** | **0.3552** | **18.93%** | 10/10 | 4/10 | 0/10 | 0/10 | **0/10** | **90.9 s** |

## 3. Checkpoint Decision

- **Retrieval finding confirmed**: `D_graphlox_v28` nearly **doubled** file recall (`45.83%` vs BM25 `23.33%`) and improved F1 by `+59%` (`0.3552` vs `0.2233`) across 10 distinct repositories.
- **Model-floor finding confirmed**: Local `qwen2.5-coder:7b` (`Q4_K_M`) hit a `0/30` capability floor under raw unified-diff generation + official SWE-bench `fail_to_pass` testing (`14/30` hunk arithmetic errors, `14/30` `git apply` failures, `2/30` test failures). Running additional 7B validation tasks would not overcome the 7B unified-diff ceiling; stopping local 7B model evaluation at Checkpoint 01 and documenting the honest frontier-model billing block (`HTTP 402`) is the scientifically sound stopping point.
