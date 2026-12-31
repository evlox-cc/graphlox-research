# Stage 08 — Retrieval Arms Verification

> **Timestamp:** `2026-12-21T20:17:00+0530`  
> **Stage:** 08 — Retrieval Arms Verification  
> **Status / Verdict:** **`PASS`**

## 1. Synthetic Non-Held-Out Verification (`4 Core Arms × 2 Budgets = 8 Cells`)

Executed read-only via `ArmContextExtractor.extract()` on `tests/fixtures/python_repositories` with sentinel evaluation labels (`SECRET_DO_NOT_LEAK.py`, `SECRET_SYMBOL_DO_NOT_LEAK`) to test isolation, budget compliance, and zero leakage:

| Arm | Budget `B` | Algorithm Version | `enable_oop_resolution` | Tokens (`Tok/B`) | Budget Compliant | `tier2_complete_ratio` | Latency (ms) | Evaluation-Label Leakage |
|---|---:|---|---|---:|:---:|---:|---:|:---:|
| `bm25_flat` | `1000` | `baseline` | `False` | `999 / 1000` | **True** | `0.67` | `13.0` | **False** |
| `bm25_flat` | `4000` | `baseline` | `False` | `2165 / 4000` | **True** | `1.00` | `7.4` | **False** |
| `aider_repomap_style` | `1000` | `baseline` | `False` | `880 / 1000` | **True** | `1.00` | `7.5` | **False** |
| `aider_repomap_style` | `4000` | `baseline` | `False` | `1704 / 4000` | **True** | `1.00` | `9.1` | **False** |
| `adco_v1_1` | `1000` | `adco_v1_1` | `False` | `147 / 1000` | **True** | `1.00` | `10.8` | **False** |
| `adco_v1_1` | `4000` | `adco_v1_1` | `False` | `147 / 4000` | **True** | `1.00` | `10.9` | **False** |
| `adco_v1_2_1` | `1000` | `adco_v1_2_1` | `True` | `920 / 1000` | **True** | `1.00` | `47.1` | **False** |
| `adco_v1_2_1` | `4000` | `adco_v1_2_1` | `True` | `1710 / 4000` | **True** | `1.00` | `44.0` | **False** |

## 2. Isolation & Wrapper Audit

- **ADCO v1.1 Frozen Isolation:** Confirmed `adco_v1_1` runs with `algorithm_version="adco_v1_1"` and `enable_oop_resolution=False`.
- **ADCO v1.2.1 Isolation:** Confirmed `adco_v1_2_1` runs with `algorithm_version="adco_v1_2_1"` and `enable_oop_resolution=True`.
- **Shared Pipeline:** All 4 arms flow through the identical `AgentRunner`, `FROZEN_PHASE_4_SYSTEM_PROMPT`, `FrozenInferenceConfig`, `TiktokenTokenizer`, and `SubprocessDockerRunner`.
- **Zero Algorithm Edits:** No retrieval or optimization code was modified. All `140 / 140` unit and integration tests pass.
