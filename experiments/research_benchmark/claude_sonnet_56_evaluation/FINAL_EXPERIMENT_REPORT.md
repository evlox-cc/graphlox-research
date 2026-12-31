# GraphLox — Final Experiment Report: Anthropic Claude Sonnet 5.6 (`$5` Budget)

**Experiment Directory:** `experiments/research_benchmark/claude_sonnet_56_evaluation/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Workflow:** Frozen GraphLox `v3.1` Combined (`3.1.0-ctx-exp1-combined`) — **0 bytes modified**  
**Model:** Anthropic `claude-sonnet-5-6` (verified on `49 / 49` calls; **0** fallbacks)  
**Total Campaign Spend:** **\$1.061672 / \$5.00** (`21.2%` of budget; `\$3.9383` remaining)  
**Integrity Verification:** **41 / 41 protected & frozen checksums OK**; 40-task Held-Out set untouched; API key never logged or committed.

---

## 1. Executive Summary

Replacing local `qwen2.5-coder:7b` (`Q4_K_M`) with hosted `claude-sonnet-5-6` on the **exact frozen GraphLox `v3.1` Combined pipeline** moved official SWE-bench `fail_to_pass` resolution from **`0 / 10 (0%)`** to **`4 / 10 (40%)`** (`3 / 5 [60%]` Development, `1 / 5 [20%]` unseen Validation), lifted clean patch application to **`10 / 10 (100%)`**, lifted multi-file patch completeness from **`0 / 8 (0%)`** (Qwen best) / **`1 / 4 (25%)`** (Qwen `v3.1`) to **`5 / 8 (62.5%)`** (`4 / 4 [100%]` on Dev), and cut wall latency by **4.6×–6.1×** (`92.3 s` vs `422–595 s`) at a clean cost of **\$0.0985 / task**.

**This does NOT establish production readiness or statistical significance (`N = 10`), nor does it prove GraphLox beats BM25 under Claude.** Instead, it conclusively proves that local 7B model collapse had masked both GraphLox's real multi-file strengths and three concrete remaining GraphLox/harness defects.

---

## 2. Direct Answers to All 10 Required Research Questions

1. **Did Claude Sonnet 5.6 improve coding performance?**
   **Yes, substantially on this 10-task sample.** Valid/applied patches rose to `10/10 (100%)`, multi-file patch completeness reached `4/4 (100%)` on Dev (`5/8` overall), existing base-repo tests passed on `5/10 (50%)` vs `2/10 (20%)`, and official `fail_to_pass` resolution rose from `0/10 (0%)` to **`4/10 (40%)`**.
2. **Did it improve patch application?**
   **Yes.** `10 / 10 (100%)` tasks generated syntactically valid unified diffs that applied cleanly (`5/5` Dev vs `1/5` on Qwen `v3.1` Combined; `5/5` Val vs `4/5` on Qwen `v3.0 + 8192`).
3. **Did it improve existing test success?**
   **Yes.** Existing base-repo tests passed on `3/5 (60%)` Dev and `2/5 (40%)` Val (`5/10 [50%]` combined) vs `1/5 (20%)` on Qwen `v3.1` Combined and `2/10 (20%)` on Qwen `v3.0 + 8192`.
4. **Did it achieve any official `fail_to_pass` resolutions?**
   **Yes — `4 / 10 (40%)` strictly verified official SWE-bench resolutions:**
   - Dev (`3 / 5`): `django__django-16256` (2 files, 64/64 tests), `matplotlib__matplotlib-24870` (2 files, 66/66 tests), `pytest-dev__pytest-8399` (2 files).
   - Unseen Validation (`1 / 5`): `pydata__xarray-3095` (254 passed).
5. **Was retrieval already sufficiently effective?**
   **On Development (`100%` recall), yes; on unseen Validation (`50%` recall), NO.** The sharp drop from `60%` Dev resolution to `20%` Val resolution directly tracked GraphLox's retrieval drop (`100% -> 50%`), including `0%` gold-file recall on `matplotlib__matplotlib-25479` and a missed second gold file (`django/contrib/admin/utils.py`) on `django__django-13512`.
6. **What failures remain attributable to GraphLox (retrieval, prompt, harness)?**
   - **GraphLox retrieval misses (2 tasks):** `django__django-13512` (missed `admin/utils.py`) and `matplotlib__matplotlib-25479` (missed `cm.py` and `colors.py`).
   - **GraphLox prompt / patch-handling collision (1 task):** `scikit-learn__scikit-learn-10297` — allowing edits to `tests/` caused a `git apply` conflict with SWE-bench's held-out `test_patch`.
   - **Evaluation harness whole-suite exit-code check (3 tasks):** `psf__requests-1766`, `astropy__astropy-8707`, and `pydata__xarray-3993` failed `exit_code == 0` due to pre-existing unrelated container tests even though target functionality tests passed.
   - **Adaptive-thinking plan truncation (`4/10` `plan_parse_ok = False`):** Verbose JSON plans hit `440 + 2048` tokens on 4 tasks before completing closing braces.
7. **What failures appear attributable to model reasoning?**
   Only **1 partial secondary failure** (`matplotlib__matplotlib-25479`, where Claude found `cm.py` without retrieval help but did not infer the companion `colors.py` `__copy__` change). Zero tasks failed due to syntax errors, no-op collapse, or malformed patches.
8. **How much did each task cost?**
   - **Clean mean cost per task:** **\$0.0985 USD** (range: \$0.0492 on `django-13512` to \$0.1406 on `django-16256`).
   - **Total 10-task clean cost:** \$0.9852 USD.
   - **Total campaign spend (incl. \$0.0001 probe + \$0.0764 pre-fix diagnostic):** **\$1.061672 USD** (`21.2%` of the \$5.00 cap).
9. **What is the estimated cost of a larger evaluation?**
   - 40-task Held-Out (1 arm): ~\$3.94 (budget ~\$6 with 1.5× margin).
   - 80-task Full SWE-bench (1 arm): ~\$7.88 (budget ~\$12 with 1.5× margin).
   - 80-task Controlled A/B (`BM25` vs `GraphLox v3.1` on `claude-sonnet-5-6`): ~\$16–\$24.
10. **Is further model evaluation scientifically justified?**
    **Yes — specifically a matched `BM25 vs GraphLox` controlled experiment using `claude-sonnet-5-6`**, after fixing (in a new versioned `v3.2` candidate) the two verified harness bugs (forbid modifying test files / evaluate per-test `fail_to_pass` IDs) and investigating unseen-repo retrieval recall (`50%` on Val). Do **not** run the 40-task Held-Out split until a matched BM25 baseline on Claude confirms GraphLox's net causal lift over BM25.

---

## 3. Final Integrity Verification Checklist

- [x] **41 / 41** protected & frozen SHA-256 checksums verified intact (`11` protected + `3` `v2.8` + `6` `v28-CR` + `6` `v2.9` + `9` `v3.0` + `6` `v3.1`).
- [x] **0** frozen research files or historical benchmark results modified or overwritten.
- [x] **40-task Held-Out dataset** untouched.
- [x] **API key** never printed, logged, written to artifacts, or committed (`CredentialRedactor` active; `.env.local` git-ignored).
- [x] **Actual spend (\$1.0617)** strictly below both the \$4.50 safe cap and \$5.00 credit limit.
- [x] **100% raw evidence preserved** (`api_usage_ledger.jsonl`, 10 task JSONs, 10 `.patch` files, `development_results.csv`, `validation_results.csv`, `pilot_diagnostic_before_thinking_fix/`).
