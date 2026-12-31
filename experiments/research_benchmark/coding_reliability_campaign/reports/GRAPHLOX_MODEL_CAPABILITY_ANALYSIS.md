# GraphLox — Model Capability Analysis (Local `7B` vs Blocked Hosted Frontier Models)

**Date**: 2026-12-28  
**Local Diagnostic Model**: `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`)  
**Hosted Frontier Models**: `anthropic/claude-sonnet-5.6`, `deepseek/deepseek-v3.2` (**`BLOCKED — BILLING (HTTP 402)`**, `\$0.00` prepaid OpenRouter credits; zero paid calls issued in this campaign)

---

## 1. Separating the Three Capability Questions on Local `qwen2.5-coder:7b`

Across **85 total live local `qwen2.5-coder:7b` coding runs** (`30` historical `ollama_dev_10` + `12` `prompt_study_dev4` + `16` new `dev10_cr_both` + `15` `val5_gate` + `10` `heldout5_final` + `2` control checks):

### Question 1: Can `qwen2.5-coder:7b` understand the task?
- **Partially YES for localized single-file bugs**: When given the exact target method (`scikit-learn__scikit-learn-10297` `RidgeClassifierCV.__init__` and `django__django-16256` `related_descriptors.py`), `qwen2.5-coder:7b` produced accurate diagnoses and semantically correct code edits (`29/29` official tests passed on `sklearn-10297`; accurate `async def acreate/aget_or_create/aupdate_or_create` on `django-16256`).
- **NO for multi-file architectural bugs**: On tasks spanning 2–4 interdependent modules (`astropy-13398`, `django-16256` 2nd file, `pytest-8399`, `sphinx-10673`), single-turn 7B consistently edited only 1 file or misunderstood cross-module invariants.

### Question 2: Can `qwen2.5-coder:7b` reliably use retrieved context?
- **Only when the exact target function body is present verbatim**: Lifting `GoldSymLineCov` (`8.6% -> 15.1%`) lifted `P1` application on Dev `0/10 -> 2/10` and unlocked `sklearn-10297`.
- **Sensitive to formatting & strict copying**: In `P3_verbatim_search_replace`, `7B` obeyed block tags `100%`, yet frequently **paraphrased or uniformly dedented** `<<<SEARCH` lines (`11/20` compile failures across Dev+Val+Held-Out). In `P2`/`P3` 1-shot repair, `7B` failed **`8 / 8` (`0%`)** repair attempts, repeating the identical error verbatim.

### Question 3: Once a patch DOES apply cleanly, how often does `qwen2.5-coder:7b` solve the real bug?
Look at the **strictly conditioned test pass rate across ALL cleanly applied patches** in our campaign (`Dev 10 + Val 5 + Held-Out 5`, `20` unique tasks):

| Arm (`N = 20` Tasks Total) | Cleanly Applied & Executed in Official SWE-bench Docker | Passed Official `fail_to_pass` Tests | Conditional Solve Rate (Given Clean Apply) |
|---|---:|---:|---:|
| `Frozen v2.8 + P1` | 4 / 20 (20%) | 0 / 20 | **0 / 4 (0.0%)** |
| `v28-CR + P3` | **7 / 20 (35%)** | **1 / 20** (`sklearn-10297`) | **1 / 7 (14.3%)** |
| `v28-CR + P1` (`Dev 10 + Val 5`, `N=15`) | 2 / 15 (13%) | 0 / 15 | **0 / 2 (0.0%)** |
| **Combined Across All Arms (Cleanly Applied)** | **13 applied runs** | **1 official pass** | **1 / 13 (7.7%) — `92.3%` failed official tests!** |

---

## 2. Why Frontier Model Evaluation Remains Mandatory

- Local `qwen2.5-coder:7b` (`Q4_K_M`) fails **`92.3%` (`12/13`) of cleanly applied patches** on official SWE-bench `fail_to_pass` tests.
- Per Section 8 & Section 18 rules, we **cannot** classify the entire system as purely `MODEL-LIMITED` (`Option C`) from local `7B` alone because:
  1. Hosted frontier models (`anthropic/claude-sonnet-5.6`, `deepseek/deepseek-v3.2`) remain **`BLOCKED — BILLING (HTTP 402)`** (`\$0.00` OpenRouter prepaid balance).
  2. Single-turn `2K` gold-symbol source-line coverage is still only **`13.2%`** across `N = 80` (`21.7%` at 4K) — proving **context coverage** AND **patch formatting** ALSO limit success independently of model size!
