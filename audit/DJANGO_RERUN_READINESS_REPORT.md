# Django Benchmark Rerun Readiness Report

**Date**: 2026-12-25  
**Target Repository**: `https://github.com/django/django` @ commit `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`  
**ADCO v1.2.1 Engineering Readiness**: **READY** (`1.511s` mean / `1.430s` median warm retrieval, `30/30` byte-exact equivalence verified)

---

## 1. Proposed Benchmark Configuration (No Live Calls Executed Here)

### Experimental Arms (5 Distinct Conditions)
1. **Unconstrained Conventional Agent Baseline** — multi-turn `rg`/`git grep` + file reading with realistic context cap (32K) to measure true baseline token consumption.
2. **BM25 Chunk/Symbol Retrieval Baseline** — strong lexical IR baseline at matched budgets.
3. **Original Reference ADCO v1.2.1 (`use_fast_engine=False`)** — reference anchor (small timing subsample).
4. **Optimized ADCO v1.2.1 (`use_fast_engine=True`)** — semantically equivalent fast engine (`~1.5s` retrieval).
5. **Experimental ADCO v1.3 Variant (Future, Separately Versioned)** — compact grouped edges (`-57.6%` edge tokens), task-aware `tests/` gating, and calibrated precision-aware early stopping.

### Required Model & Harness Controls
- **Model Capability Gate (Blocker for Local 7B)**: Do **not** rerun with `qwen2.5-coder:7b` (Q4_K_M) in single-turn raw-diff mode — our failure analysis proved it fails `37/40` coding tasks even with 100% recall. Require a model that achieves **`>= 35%` pass rate on a 10-task oracle-context pilot** (e.g., `qwen2.5-coder:32b` or a capable frontier coding model).
- **Agent Harness**: Multi-turn execution with **structured file-edit tools** (search-and-replace) and **isolated `runtests.py` test feedback**, exercising GraphLox's Two-Zone append-only prefix caching (`Zone 1` + `Zone 2`).
- **Task Set**: Expand from 15 to **50–100 verified SWE-bench-style tasks** across Django (+ 2 additional repos such as `pytest` / `scikit-learn`) for statistical power.

---

## 2. Evaluation Metrics & Statistical Gate

- **Primary Metrics**:
  1. Cumulative billed input tokens across all turns (paired Wilcoxon test + 95% CI).
  2. Task resolution rate (end-to-end test pass in isolated worktree).
  3. Cost / input tokens per successfully solved task.
- **Secondary Metrics**: Retrieval latency (median/p95), File & Symbol Precision/Recall/F1, output tokens, tool-call count, context redundancy %, agent wall time.
- **Non-Inferiority Requirement**: Pre-register margin $\Delta_{\text{NI}} = -5.0\text{ pp}$ using paired Newcombe-Wilson 95% CI for $p_{\text{GraphLox}} - p_{\text{Baseline}}$; claim non-inferiority only if lower bound exceeds $-5.0\text{ pp}$.

---

## 3. Readiness Verdict & Outstanding Blockers

| Gate | Status | Detail |
|---|---|---|
| ADCO v1.2.1 latency `< 2.0s` on Django | **PASS** | `1.430s` median / `1.511s` mean warm retrieval (`26.7×` faster) |
| Semantic equivalence vs frozen ADCO v1.2.1 | **PASS** | `30/30` (100.0%) byte-for-byte rendered match; `34/34` unit tests pass |
| Protected research artifacts untouched | **PASS** | ADCO v1.1, frozen specs, and Django datasets verified intact via SHA-256 |
| Capable model + multi-turn edit harness | **BLOCKER (External)** | Must replace `qwen2.5-coder:7b` single-turn diff harness before spending compute on a full rerun |
| ADCO v1.3 context-policy variant | **OPTIONAL / NEXT** | Compact grouped edges (`-57.6%`) + `tests/` gating + precision-aware stopping designed and ready for isolated implementation |

**Conclusion**: The GraphLox ADCO v1.2.1 engine itself is **safe and ready** for a Django rerun from an engineering and correctness standpoint, **provided** the rerun uses a capable model (`>= 35%` oracle pass rate) and a multi-turn structured edit/test harness.
