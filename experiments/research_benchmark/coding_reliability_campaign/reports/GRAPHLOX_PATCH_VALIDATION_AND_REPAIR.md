# GraphLox — Patch Validation & Repair Evaluation

**Date**: 2026-12-28 | **Implementation**: `src/graphlox/product/v28_coding_reliability/patch_pipeline.py`  
**Raw Data**: `development/prompt_study_dev4_summary.json`, `development/dev10_cr_both_summary.json`

---

## 1. Strict Deterministic Validator (`validate_unified_diff_strict`)

Enforces all 8 required invariants deterministically without ever silently rewriting an invalid patch:
1. Non-empty patch check.
2. Required `--- ` and `+++ ` file header verification.
3. Path confinement (rejects absolute paths, Windows drives, and `..` traversal components).
4. Duplicate file header detection.
5. Unified-diff grammar check (rejects unstripped markdown fences and unexpected line prefixes).
6. Exact `@@ -old_start,old_count +new_start,new_count @@` old-line count verification.
7. Exact new-line count verification.
8. Non-zero hunk presence verification.

Verified by unit tests in `tests/unit/product/test_v28_coding_reliability.py` (passes `231/231` offline suite).

---

## 2. Auditable 1-Shot LLM Repair Experiment (Development Split, `N = 8` Repair Attempts)

We explicitly tested whether feeding back the exact validator or `git apply --check` error message in a second turn allows `qwen2.5-coder:7b` to repair malformed diffs, **strictly separating original vs repaired validity**:

| Protocol | Tasks | Original Valid | Original Applied | Repair Attempts | Repaired Valid | Repaired Applied | Repair Success Rate | Extra Prompt Tokens per Repair |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `P2_diagnosis_diff_repair` | 4 | 2/4 | 0/4 | 4 | 1/4 | 0/4 | **0 / 4 (0.0%)** | +2,676 tok |
| `P3_verbatim_search_replace` *(pre-indent fix)* | 4 | 0/4 | 0/4 | 4 | 0/4 | 0/4 | **0 / 4 (0.0%)** | +2,812 tok |
| **Combined Repair Total** | **8** | **2/8** | **0/8** | **8** | **1/8** | **0/8** | **0 / 8 (0.0%)** | **+2,744 tok (+101%)** |

### Empirical Finding on 7B Self-Repair
On `qwen2.5-coder:7b` (`Q4_K_M`, `temperature=0`), 1-shot LLM self-repair had a **`0.0%` (`0/8`) application recovery rate** while **doubling input token consumption** (`+101%`) and adding `~65–85s` wall latency per failure. The 7B model repeatedly reproduced the exact same hunk-header arithmetic error (e.g., `(-7,+7)` vs `(-6,+6)` on both `django-16256` and `sklearn-10297`).

---

## 3. Deterministic Compilation vs LLM Repair (`P3` Uniform-Indent Compiler)

Instead of asking a 7B model to count diff hunk headers or self-repair arithmetic, `compile_search_replace_to_diff()` delegates unified-diff generation to Python's `difflib.unified_diff` after verifying:
1. Strict path confinement inside `snapshot_root`.
2. Unique exact verbatim match (or unique exact match modulo trailing whitespace / a single uniform block indentation shift — zero fuzzy heuristics; ambiguous matches and paraphrases are strictly rejected).
3. Strict validation of the compiled unified diff via `validate_unified_diff_strict()`.

**Measured Result on Dev 10 (`dev10_cr_both`, `rep=0`, zero repair calls)**:
- **100% (`4 / 4`)** of compiled `P3` patches passed strict validation AND applied cleanly in isolated git worktrees!
- Clean patch application rose from **`0 / 10` (Frozen v2.8 + P1)** to **`4 / 10` (`40%`)**, official Docker test execution rose from **`0 / 10` -> `4 / 10`**, and **`scikit-learn__scikit-learn-10297`** achieved **`29 / 29` official SWE-bench test pass (`RESOLVED_F2P = True`)** with **zero repair token overhead**!
