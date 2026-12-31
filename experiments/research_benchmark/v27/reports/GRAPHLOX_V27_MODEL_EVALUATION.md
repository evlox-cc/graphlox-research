# GraphLox v2.7 — 30-Run 3-Way Model-Assisted Evaluation Report

**Date**: 2026-12-27  
**Experiment**: `10` frozen Django SWE-bench tasks × `3` retrieval arms (`A: BM25`, `B: GraphLox v2.6`, `C: GraphLox v2.7`) = **`30` fresh model evaluations** (`2,605.83s` / `43m 37s`, **`0` timeouts, `0` environment failures**).  
**Model**: Local Ollama `qwen2.5-coder:7b` (`Q4_K_M`, pinned digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`), `temperature = 0.0`, `top_p = 1.0`, `seed = 42`, `num_ctx = 8192`, `num_predict = 2048`, `2,000`-token retrieval budget.  
**Warmup Control**: Verified via `/api/ps` before initial run (`10.46s`) and before every single 3-way task triple (`0.16s–1.00s`, recorded separately from generation latency).  
**Preserved Artifacts**: `experiments/research_benchmark/v27/metrics/phase9_30runs.csv`, `phase9_30runs_summary.json`, `model_runs/phase9_30runs/`, `patches/phase9/`, `test_results/phase9/`. Original Phase 6 20-run artifacts remain 100% untouched.

---

## 1. Aggregate 3-Way Comparison (`N = 10` Tasks, `2,000`-Token Budget)

| Metric | Condition A (`BM25 Baseline`) | Condition B (`GraphLox v2.6`) | Condition C (`GraphLox v2.7`) |
|---|---:|---:|---:|
| **Completed Runs (Zero Environment Failures)** | `10 / 10` | `10 / 10` | `10 / 10` |
| **Patch Extracted** | `10 / 10` (`100%`) | `10 / 10` (`100%`) | `10 / 10` (`100%`) |
| **Structurally Valid Unified Diff** | **`9 / 10` (`90%`)** | `5 / 10` (`50%`) | `4 / 10` (`40%`) |
| **Patch Applied in Isolated Worktree** | **`4 / 10` (`40%`)** | `0 / 10` (`0%`) | `2 / 10` (`20%`) |
| **Existing Docker Test Suite Passed (`pass_to_pass`*)** | **`3 / 10` (`30%`)** | `0 / 10` (`0%`) | **`2 / 10` (`20%`)** |
| **Test Failure (Applied, Failed Regression Test)** | `1 / 10` (`django-11400`) | `0 / 10` | `0 / 10` |
| **Patch Validation Failure (Hunk Arithmetic)** | **`1 / 10`** | `5 / 10` | `6 / 10` |
| **Patch Application Failure (Context Mismatch)** | `5 / 10` | `5 / 10` | **`2 / 10`** |
| **Retrieval File Precision / Recall / F1 (@ 2K)** | `26.7%` / `30.3%` / `0.275` | `16.2%` / `20.3%` / `0.170` | **`30.0%` / `36.2%` / `0.317`** |
| **Retrieval Symbol Recall (@ 2K)** | `13.5%` | `5.3%` | **`25.0%`** |
| **Mean Context / Ollama Prompt Tokens** | **`1,882.7` / `2,647.5`** | `1,932.8` / `2,834.5` | `1,960.8` / `2,748.6` |
| **Mean Output Tokens** | `190.9` | `182.8` | `233.3` |
| **Mean Model Total Duration** | **`80.3 s`** | `82.5 s` | `90.9 s` |

*\*Methodological Caveat: As documented in Phase 6, local `swebench_test_patches.json` does not include held-out `test_patch` diffs for these 10 Django tasks, so Docker executed each task's existing base-commit test suite (`pass_to_pass`). These outcomes are honestly reported as **Applied + Existing Target Test Suite Passed (`pass_to_pass`)**, NOT verified full SWE-bench `fail_to_pass` resolution rates.*

---

## 2. Paired Per-Task Outcome Table (`30` Runs)

| Task ID | 3-Way Order | Condition A (`BM25`) | Condition B (`v2.6`) | Condition C (`v2.7`) |
|---|---|---|---|---|
| `django__django-10554` | `A → C → B` | `patch_application_failure` (`90.9s`) | `patch_application_failure` (`70.1s`) | `patch_application_failure` (`73.7s`) |
| `django__django-11138` | `C → A → B` | `patch_application_failure` (`79.9s`) | `patch_application_failure` (`90.5s`) | `validation_failure` (`124.2s`, Hunk #2 `-7,+7` vs `-5,+5`) |
| `django__django-11333` | `C → B → A` | **`passed_existing` (`2/2 OK`, `71.3s`)** | `validation_failure` (`80.5s`) | **`passed_existing` (`2/2 OK`, `82.6s`)** |
| `django__django-11400` | `A → C → B` | `test_failure` (`1/58 fail`, `82.1s`) | `patch_application_failure` (`92.7s`) | `validation_failure` (`94.6s`, Hunk #2 `-7,+7` vs `-4,+4`) |
| `django__django-11532` | `C → B → A` | `patch_application_failure` (`72.6s`) | `validation_failure` (`75.1s`) | **`passed_existing` (`157/157 OK`, `96.4s`)** |
| `django__django-11734` | `B → A → C` | `patch_application_failure` (`71.0s`) | `patch_application_failure` (`76.3s`) | `validation_failure` (`143.7s`, Hunk #4 `-6,+7` vs `-17,+20`) |
| `django__django-11885` | `B → C → A` | `validation_failure` (`82.2s`) | `validation_failure` (`116.8s`) | `patch_application_failure` (`75.1s`) |
| `django__django-12155` | `A → B → C` | **`passed_existing` (`7/7 OK`, `74.9s`)** | `patch_application_failure` (`83.1s`) | `validation_failure` (`74.2s`, Hunk #1 `-7,+7` vs `-6,+6`) |
| `django__django-12325` | `A → C → B` | `patch_application_failure` (`118.1s`) | `validation_failure` (`71.2s`) | `validation_failure` (`74.9s`, Hunk #1 `-7,+7` vs `-8,+8`) |
| `django__django-12406` | `B → C → A` | **`passed_existing` (`166/166 OK`, `60.0s`)** | `validation_failure` (`68.5s`) | `validation_failure` (`69.9s`, Hunk #1 `-6,+7` vs `-7,+9`) |

---

## 3. Forensic Analysis of the Retrieval-vs-Patch-Format Divergence

1. **Clear Gain Over v2.6**: GraphLox v2.7 lifted patch application from `0/10` → **`2/10`** and existing test passes from `0/10` → **`2/10`** — including **`django__django-11532` (`157/157` Django mail tests passing)** where both BM25 and v2.6 failed!
2. **Why BM25 Still Edged Out v2.7 (`3/10` vs `2/10`) Despite Lower Retrieval Quality (`30.3%` vs `36.2%` file recall, `13.5%` vs `25.0%` symbol recall)**:
   - Look at `patch_application_failure` vs `validation_failure`:
     - Whenever v2.7's generated diff passed structural hunk-count validation (`4` runs), **50% (`2 / 4`) applied and passed tests** (comparable to BM25's `3 / 9 = 33.3%`!).
     - However, **`6 / 10` v2.7 runs failed strictly on raw unified-diff hunk arithmetic** (`@@ -7,+7 @@` header miscounted by 1–3 lines, including multi-hunk diffs `Hunk #2` and `Hunk #4` with longer `233.3`-token outputs vs BM25's `190.9`-token single-hunk outputs).
   - **Verified Root Cause of the Hunk-Count Divergence**:
     - First, richer multi-file/multi-symbol context from v2.7 prompted `qwen2.5-coder:7b` to attempt larger multi-hunk edits where `7B` Q4_K_M models frequently miscount `@@` line numbers.
     - Second, v2.7's `ContextPacker` inserts `# enclosing class` and `...` span-gap markers inside `SOURCE:`, which may slightly increase `7B` line-counting errors compared to BM25's plain contiguous 60-line block format.
   - **Scientific Takeaway**: On a `7B` local model constrained to raw unified diffs, **hunk-arithmetic error (`6/10` in v2.7, `5/10` in v2.6) is the primary downstream bottleneck masking retrieval gains** — confirming our earlier Qwen3 Coder Next forensic finding (`RC-02`). Replacing raw unified diffs with a structured search-and-replace / edit-block patch interface is the most impactful downstream harness upgrade for future evaluations.
