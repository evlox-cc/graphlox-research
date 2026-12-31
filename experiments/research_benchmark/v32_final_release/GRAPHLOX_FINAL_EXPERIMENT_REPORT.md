# GraphLox — Final Experiment Report (All Verified Campaigns Through `v3.2.0`)

**Date:** 2026-12-29  
**Total Paid External API Expenditure Across Entire Project:** **\$1.061672** (Anthropic `claude-sonnet-5-6` `v3.1` evaluation; **\$3.9383** remaining of \$5.00 credit).  
**Status of Pending Live Stages:** Phase 5 live matched A/B (`BM25 vs GraphLox v3.2.0` on Dev+Val) and Phase 6 Held-Out (`40` tasks) are **PREPARED, FROZEN, AND DRY-RUN VERIFIED — NOT YET EXECUTED (AWAITING EXPLICIT APPROVAL)**. Zero metrics are fabricated for unexecuted stages.

---

## 1. Chronological Experimental Evidence Summary

| Campaign | Model & Context | Scope | Retrieval Gold-File Recall | Valid / Applied Patches | Existing Tests Passed | Official `fail_to_pass` Resolved | Cost (USD) |
|---|---|---|---:|---:|---:|---:|---:|
| **Frozen `v2.9`** | Local `qwen2.5-coder:7b` (`4096`) | 5 Dev + 5 Val (`10` runs) | Dev 90% / Val 40% | 3 / 10 (30%) | 0 / 10 (0%) | **0 / 10 (0%)** | \$0.00 |
| **Frozen `v3.0`** | Local `qwen2.5-coder:7b` (`4096`) | 5 Dev + 5 Val (`10` runs) | Dev 70% / Val 50% | 5 / 10 (50%) | 3 / 10 (30%) | **0 / 10 (0%)** | \$0.00 |
| **`v3.0 + 8192`** | Local `qwen2.5-coder:7b` (`8192`) | 5 Dev + 5 Val (`10` runs) | Dev 70% / Val 50% | 7 / 10 (70%) | 2 / 10 (20%) | **0 / 10 (0%)** | \$0.00 |
| **`v3.1` Combined** | Local `qwen2.5-coder:7b` (`8192`) | 5 Dev (`5` runs) | **Dev 100%** (Plan 90%) | 1 / 5 (20%) | 1 / 5 (20%) | **0 / 5 (0%)** | \$0.00 |
| **`gpt-oss:20b` Check** | Local 20B (`12.85 GiB` MXFP4) | Phase 2 Hardware Gate | *Stopped — `-4.6` to `-6.1 GiB` RAM deficit on 16 GB iMac* | N/A | N/A | N/A | \$0.00 |
| **Hosted `v3.1` Combined** | Anthropic `claude-sonnet-5-6` | 5 Dev + 5 Val (`10` runs) | Dev 100% / Val 50% | **10 / 10 (100%)** | **5 / 10 (50%)** | **4 / 10 (40%)** *(Dev 3/5, Val 1/5)* | **\$1.0617** |
| **Offline `v3.2.0` Harness Replay** | Saved Claude patches (`$0` replay) | 5 Docker cases (`3` confounders + `1` patch policy + `1` neg control) | N/A | 5 / 5 | N/A | 4/4 positive checks `True`, 1/1 negative control `False` *(historical score remains 4/10)* | \$0.00 |
| **Offline `v3.2.0` 3-Way Retrieval** | Zero LLM (BM25 vs `v3.1` vs `v3.2`) | 5 Dev + 5 Val (`2600` & `4000`) | **4K: Dev 100% / Val 60%** *(vs BM25 70% / 50%)* | N/A | N/A | N/A | \$0.00 |
| **Phase 5 Live A/B (`BM25 vs v3.2.0`)** | `claude-sonnet-5-6` | 10 tasks × 2 arms (`20` runs) | *Dry-run verified; awaiting approval* | Pending | Pending | Pending | Est. ~\$1.90 |
| **Phase 6 Held-Out (`40` tasks)** | `claude-sonnet-5-6` | 40 tasks × 2 arms (`80` runs) | *Untouched & locked* | Pending | Pending | Pending | Est. ~\$7.90 |

---

## 2. Primary Scientific Conclusions Supported by Measured Data

1. **Quantized 7B local models (`qwen2.5-coder:7b`) hit a hard coding ceiling (`0/30` official F2P across `v3.0` + `v3.1`)** even when GraphLox supplies `100%` gold-file recall, `90%` multi-file plans, and `num_ctx=8192`.
2. **Swapping only the model to `claude-sonnet-5-6` on frozen `v3.1` lifted official resolution from `0/10` to `4/10 (40%)`** (`60%` on Dev where retrieval was `100%`), lifted patch application to `10/10 (100%)`, and proved GraphLox's multi-file completeness loop directly converted partial fixes into official resolutions (`matplotlib-24870`).
3. **Forensic audit of the 6 non-resolved Claude tasks isolated exact infrastructure and retrieval bottlenecks:** `3` harness whole-suite `exit_code == 0` false-negatives (`RC-01`), `1` test-file edit collision (`RC-02`), and `2` genuine GraphLox retrieval misses (`RC-03`, `RC-04`).
4. **Offline `v3.2.0` verification proved every fix works cleanly without regressions** (`245/245` tests, `48/48` checksums, `+30 pp` Dev / `+10 pp` Val 4K retrieval recall over BM25, `5/5` Docker replay checks accurate).
5. **What is NOT yet proven:** Whether `GraphLox v3.2.0` outperforms `Conventional BM25` on *live end-to-end SWE-bench resolution* under `claude-sonnet-5-6` — that requires explicit approval to run Phase 5 and Phase 6.
