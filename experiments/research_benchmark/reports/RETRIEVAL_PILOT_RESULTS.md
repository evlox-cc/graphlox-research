# GraphLox Research Benchmark — Phase 1 Retrieval-Only Pilot & Pipeline Validation Results

**Date**: 2026-12-27  
**Experiment**: `research_benchmark_django_10_v1`  
**Scope**: `10` deterministic Django SWE-bench Verified tasks × `2` conditions (`A: Conventional BM25` vs `B: GraphLox v2.6`) × `5` budgets (`500`, `1,000`, `2,000`, `4,000`, `8,000`) = **`100` retrieval runs** (`213.22s`), plus **1-task Ollama pipeline validation** (`django__django-10554`, `qwen2.5-coder:7b`).  
**Protected Checksums**: **`11 / 11` EXACT MATCH** (verified before and after execution).

---

## 1. Aggregate Retrieval Results (100 Runs — Honest Empirical Outcome)

| Budget | Cond A (BM25) File Recall | Cond B (GraphLox v2.6) File Recall | Cond A File Precision | Cond B File Precision | Cond A File F1 | Cond B File F1 | Cond A Sym Recall | Cond B Sym Recall | Cond A Irrel Files | Cond B Irrel Files | Cond A Tokens | Cond B Tokens | Cond A Query ms | Cond B Query ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **500** | `3.33%` | **`8.33%`** | `10.00%` | **`15.00%`** | `0.0500` | **`0.1000`** | **`4.00%`** | `2.00%` | **`0.9`** | `1.5` | `427.5` | `433.5` | **`209.8`** | `1,217.8` |
| **1,000** | **`22.33%`** | `18.33%` | **`50.00%`** | `23.33%` | **`0.3071`** | `0.1967` | **`7.75%`** | `5.33%` | **`0.7`** | `2.6` | `840.6` | `910.6` | **`200.6`** | `972.6` |
| **2,000** | **`30.33%`** | `20.33%` | **`26.67%`** | `16.17%` | **`0.2750`** | `0.1701` | **`13.50%`** | `5.33%` | **`1.7`** | `4.5` | `1,882.7` | `1,932.8` | **`197.0`** | `959.9` |
| **4,000** | **`37.33%`** | `25.33%` | **`24.83%`** | `7.85%` | **`0.2788`** | `0.1159` | **`19.25%`** | `6.58%` | **`2.9`** | `8.5` | `3,868.0` | `3,882.9` | **`207.2`** | `1,005.2` |
| **8,000** | **`46.17%`** | `25.33%` | **`14.83%`** | `5.98%` | **`0.2110`** | `0.0952` | **`20.00%`** | `16.58%` | **`6.3`** | `11.5` | `7,848.2` | `6,956.6` | **`214.2`** | `1,034.6` |

- **Budget Compliance**: **`100 / 100` (`100.0%`)** across both conditions and all 5 budgets.
- **Cold Indexing Latency (mean across 10 Django snapshots)**:
  - Condition A (BM25): **`4,849.1 ms`**
  - Condition B (GraphLox v2.6 SQLite): **`10,122.8 ms`** (`2.09×` BM25)
- **Per-Query Latency (mean)**:
  - Condition A (BM25): **`197–214 ms`**
  - Condition B (GraphLox v2.6): **`960–1,218 ms`** (`~4.8×` BM25)

---

## 2. Honest Scientific Finding & Root-Cause Diagnosis

**Negative Result on RQ1 & RQ3 for `RepoIntelligenceEngine` (`v2.6`) at 1K–8K budgets**:
- At `500` tokens, GraphLox v2.6 outperformed BM25 on file recall (`8.33%` vs `3.33%`) and F1 (`0.1000` vs `0.0500`) because compact symbol-level snippets fit better than 60-line chunks.
- However, at `1,000`, `2,000`, `4,000`, and `8,000` tokens, **Conventional Body-Text BM25 outperformed GraphLox v2.6** on file recall, file precision, file F1, symbol recall, irrelevant file count, and latency.
- Notable exceptions where GraphLox v2.6 beat BM25:
  - `django__django-11333` @ `4,000`: GraphLox `100%` file recall / `33.3%` symbol recall vs BM25 `50%` file recall / `0%` symbol recall.
  - `django__django-11885` @ `1,000` (`50%` vs `0%` file recall) and @ `8,000` (`100%` vs `75%` symbol recall).
  - `django__django-12325` @ `500` (`50%` vs `0%` file recall).

### Verified Root Causes in Unmodified `RepoIntelligenceEngine` (`src/graphlox/product/repo_intel.py`)
1. **No Body-Text / Literal Indexing in `RepoIntelligenceEngine.query()`**: `RepoIntelligenceEngine.query()` scores nodes strictly by symbol-name and file-path token overlap (`n.name`, `n.qualified_name`, `n.file_path`) — it does **not** search function bodies, error messages, docstrings, or string literals, whereas Conventional BM25 indexes full source chunk text. (Note: GraphLox's earlier `TaskAwareRetrievalEngine` in `engine.py` includes BM25 + `LiteralIndex`, but `RepoIntelligenceEngine` in `repo_intel.py` was not wired to body-text BM25 or `LiteralIndex`!)
2. **No IDF Weighting & No Test-File Downweighting**: Common Django issue tokens (`model`, `query`, `field`, `test`) receive equal weight to rare domain identifiers, pulling in `8.5–11.5` unrelated files (many in `tests/`) at 4K–8K budgets.

---

## 3. 1-Task End-to-End Ollama Pipeline Validation (`django__django-10554`, 2K Budget)

Randomized order (`seed=42`): `('B_graphlox_v26', 'A_bm25_baseline')` with `qwen2.5-coder:7b` (`Q4_K_M`, `temperature=0`, `top_p=1`, `seed=42`, `num_ctx=8192`).

| Order | Condition | Status / Classification | Prompt Tokens | Output Tokens | Prompt Eval | Generation | Wall Time |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | `B_graphlox_v26` | `environment_failure` (300s HTTP timeout during cold model load) | `None` | `None` | — | — | `300.03s` |
| 2 | `A_bm25_baseline` | `patch_application_failure` (`git apply --check` failed on `django/db/models/query.py:170`) | `3,177` | `165` | `48.05s` | `27.06s` | `75.50s` |

**Key Pipeline Validation Finding**:
- Once `qwen2.5-coder:7b` is warm in RAM, inference at `~3.2K` prompt tokens takes **`75.5s`** on CPU, cleanly extracts unified diffs, and validates them in isolated git worktrees without modifying snapshots.
- **Required Fix Before Phase 6**: Send a tiny 1-token Ollama warmup (`keep_alive: "10m"`) before each randomized A/B pair so the first arm is not penalized by cold model-load timeout.

---

## 4. Recommended Next Steps (Awaiting User Approval)

Per the Phase 1 stop rule, we pause here for review before running the full 10-task (20-run) model-assisted evaluation:
1. **Option 1 (Proceed to Phase 6 as-is)**: Add Ollama warmup (`keep_alive`) and run the 10-task `qwen2.5-coder:7b` patch-generation + Docker SWE-bench test evaluation comparing current unmodified `RepoIntelligenceEngine` vs BM25 (~25–35 min on CPU).
2. **Option 2 (Fix Retrieval Seed Discovery in v2.7 first, then re-run pilot)**: Wire body-text BM25 + IDF + `LiteralIndex` + test-file demotion into `RepoIntelligenceEngine` as a new versioned **`v2.7`** (preserving `v2.6` results untouched in `experiments/research_benchmark/`), then compare `BM25` vs `v2.6` vs `v2.7` before spending CPU time on 20+ Ollama runs.
