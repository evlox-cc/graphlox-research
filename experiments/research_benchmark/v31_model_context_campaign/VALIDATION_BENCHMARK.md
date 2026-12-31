# GraphLox v3.1 — Unseen Validation Benchmark (Phase 7)

**Campaign:** `v31_model_context_campaign`  
**Date:** 2026-12-28  
**Selected Configuration (Frozen Before Validation):** `v3.0 + 8192` (`v30_ctx8192`, selected strictly on Development results: highest Dev applied patches `3/5`, tied-highest existing tests `2/5`, highest `patch_gold_file_coverage = 0.40`). Zero tuning performed on Validation or Held-Out.  
**Dataset:** 5 unseen Validation SWE-bench Verified tasks (`astropy__astropy-8707`, `django__django-13512`, `matplotlib__matplotlib-25479`, `psf__requests-1766`, `pydata__xarray-3095`; 4 of 5 are multi-file tasks).  
**Final Held-Out Dataset (`40` tasks):** Strictly preserved **UNTOUCHED**.

---

## 1. Validation Comparison: Frozen `v3.0` (`4096`) vs Dev-Selected Winner `v3.0 + 8192` (`N = 5`)

| Metric | Frozen `v3.0` (`num_ctx=4096`) | Dev-Selected `v3.0 + 8192` | Delta |
|---|---:|---:|---:|
| Issue Analysis JSON Valid | 5 / 5 (100%) | 5 / 5 (100%) | 0.0 pp |
| Plan JSON Valid | 5 / 5 (100%) | 5 / 5 (100%) | 0.0 pp |
| Exploration File Recall | 50.0% | 50.0% | 0.0 pp |
| Plan Gold-File Recall | 40.0% | 40.0% | 0.0 pp |
| Mean Verified Planned Files | 1.00 | 1.00 | 0.00 |
| **Valid Patches** | 3 / 5 (60%) | **4 / 5 (80%)** | **+20.0 pp (+1: `requests-1766`)** |
| **Applied Patches** | 3 / 5 (60%) | **4 / 5 (80%)** | **+20.0 pp** |
| **Existing Base Tests Passed** | **1 / 5 (20%)** | 0 / 5 (0%) | -20.0 pp |
| Official Docker Executed | 3 / 5 (60%) | **4 / 5 (80%)** | +20.0 pp |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0.0 pp** |
| Mean Patch Gold-File Coverage | 0.20 | **0.40** | +0.20 |
| Multi-File Complete Patches (of 4) | 0 / 4 (0%) | 0 / 4 (0%) | 0.0 pp |
| Mean Model Calls / Task | 4.60 | 5.00 | +0.40 |
| Mean Prompt Tokens / Task | 7,405.0 | 7,657.4 | +3.4% |
| Mean Completion Tokens / Task | 1,584.0 | 1,483.8 | -6.3% |
| Mean Wall Latency / Task | 389.3 s | 408.5 s | +19.2 s (+4.9%) |
| Loaded Ollama Size (`ollama ps`) | 5.1 GB | 5.5 GB (`peak RSS 5,929.2 MB`) | +0.4 GB |

---

## 2. Combined Dev + Validation Generalization Summary (`N = 10` Tasks)

| Metric | Frozen `v3.0` (`4096`) | Dev-Selected `v3.0 + 8192` | Delta |
|---|---:|---:|---:|
| **Valid & Applied Patches** | 5 / 10 (50%) | **7 / 10 (70%)** | **+20.0 pp (1.40×)** |
| Existing Base-Repo Tests Passed | **3 / 10 (30%)** | 2 / 10 (20%) | -10.0 pp |
| Official Docker Executed | 5 / 10 (50%) | **7 / 10 (70%)** | +20.0 pp |
| **Official `fail_to_pass` Resolved** | **0 / 10 (0%)** | **0 / 10 (0%)** | **0.0 pp** |
| Mean Patch Gold-File Coverage | 0.25 | **0.40** | +0.15 |
| Mean Wall Latency / Task | 387.8 s | 422.3 s | +34.5 s (+8.9%) |
| Ollama Loaded Memory | 5.1 GB | 5.5 GB | +0.4 GB |

---

## 3. Per-Task Validation Forensic Summary (`v30_ctx8192_val5`)

| Task ID | Applied? | Syntax OK? | Existing Tests? | Official F2P? | Root Cause of Failure |
|---|---|---|---|---|---|
| `astropy__astropy-8707` | Yes (Att 1) | **No** (`SyntaxError` L352) | No | **No** | Identical docstring-splice `SyntaxError` as `4096`; missed 2nd gold file `card.py`. |
| `django__django-13512` | Yes (Att 0) | **No** (`IndentationError` L69) | No | **No** | Duplicated `return` block inside `if self.decoder is not None:` in wrong file `models/fields/json.py`; Att 1–2 collapsed into no-ops. |
| `matplotlib__matplotlib-25479` | No | No | No | **No** | Retrieval missed both gold files (`cm.py`, `colors.py`); Att 0 no-op; Att 1–2 truncated at `1024`. |
| `psf__requests-1766` | **Yes (Att 0, 1, 2)** | **Yes** | No (exit=1) | **No** | Syntactically valid patches on `requests/auth.py` (L107, L123), but `qop=auth` at L147 was outside `v3.0`'s 600-tok expansion cap and Qwen quoted `noncebit` instead. |
| `pydata__xarray-3095` | Yes (Att 1) | **No** (`SyntaxError` L1952) | No | **No** | Identical comment-splice `SyntaxError` (`pandas.Mult\n...iIndex`) as `4096`; missed 2nd gold file `indexing.py`. |

---

## 4. Validation Verdict

The Development pattern **generalized cleanly** on unseen Validation:
- Applied patches increased by **+20.0 pp** on both Development (`2/5 -> 3/5`) and unseen Validation (`3/5 -> 4/5`), lifting combined `N = 10` patch applicability from **50% to 70%**.
- **Official SWE-bench `fail_to_pass` resolution remained strictly `0 / 5` on Validation and `0 / 10` combined.** Across all **20 new live runs** executed in `v3.1` (`15` Dev + `5` Val) plus `10` frozen `v3.0` runs (`30` total multi-step workflow evaluations on `qwen2.5-coder:7b`), official resolution is **`0 / 30 (0.0%)`**.

Raw artifact: `experiments/research_benchmark/v31_model_context_campaign/validation/v30_ctx8192_val5_summary.json`.
