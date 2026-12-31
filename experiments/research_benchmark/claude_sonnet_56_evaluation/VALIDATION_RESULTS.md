# Unseen Validation Split Results (`N = 5` Tasks, Zero Tuning)

**Experiment:** `claude_sonnet_56_evaluation`  
**Workflow:** Identical Frozen GraphLox `v3.1` Combined (`3.1.0-ctx-exp1-combined`) — **zero changes after Development**  
**Model:** `claude-sonnet-5-6` (Anthropic Messages API)  
**Raw Summary:** `experiments/research_benchmark/claude_sonnet_56_evaluation/validation_summary.json`  
**Raw CSV:** `experiments/research_benchmark/claude_sonnet_56_evaluation/validation_results.csv`  
**Final 40-Task Held-Out Set:** Untouched.

---

## 1. Aggregate Validation Metrics (`N = 5`, 4 Multi-File Tasks)

| Metric | Measured Value |
|---|---:|
| Issue Analysis JSON Valid | **5 / 5 (100.0%)** |
| Exploration Gold-File Recall | **50.0%** *(retrieval gap vs 100.0% on Dev)* |
| Plan JSON Valid (`plan_parse_ok`) | **4 / 5 (80.0%)** |
| Plan Gold-File Recall | **70.0%** *(+20 pp above retrieval recall — Claude named missing gold files from repo knowledge!)* |
| Multi-File Plan Complete (of 4 multi-file tasks) | 1 / 4 (25.0%) |
| **Valid Patches Generated** | **5 / 5 (100.0%)** |
| **Applied Patches (`git apply`)** | **5 / 5 (100.0%)** |
| **Mean Patch Gold-File Coverage** | **70.0%** |
| **Multi-File Patch Completeness (of 4)** | 1 / 4 (25.0%) (`astropy__astropy-8707`) |
| **Existing Base-Repo Tests Passed** | **2 / 5 (40.0%)** |
| Official SWE-bench Docker Executed | **5 / 5 (100.0%)** |
| **Official `fail_to_pass` Resolved** | **1 / 5 (20.0%)** |
| Mean API Calls / Task | 4.40 |
| Mean Input / Output Tokens | 16,270.6 / 6,052.4 |
| Split Total Cost / Mean per Task | **\$0.4653** (`\$0.0931` / task) |
| Mean Wall Latency / Task | **87.3 s** |

---

## 2. Per-Task Validation Outcomes

| Task ID | Gold Files (`N`) | FRec | PlanRec | PatchCov | Valid | Applied | Existing Tests | Official `fail_to_pass` | Cost | Latency | Notes |
|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|
| `astropy__astropy-8707` | 2 | 0.50 | **1.00** | **1.00** | Yes | Yes | No *(2 unrelated CLI tests)* | Not resolved (`exit=1`, 150 passed / 2 failed) | \$0.1217 | 68.8 s | Patched BOTH `header.py` + `card.py`; `test_fitsheader_script` & `test_fitsheader_table_feature` failed |
| `django__django-13512` | 2 | 0.50 | 0.50 | 0.50 | Yes | Yes | **Yes (35/35)** | Not resolved (`1/35` failed: `test_json_display_for_field`) | \$0.0492 | 28.2 s | Fixed `forms/fields.py` (`ensure_ascii=False`), but GraphLox missed `django/contrib/admin/utils.py` |
| `matplotlib__matplotlib-25479` | 2 | **0.00** | 0.50 | 0.50 | Yes | Yes | No (`4/266` failed) | Not resolved (`4/266` failed) | \$0.1179 | 89.8 s | GraphLox retrieved 0/2 gold files; Claude found `cm.py` but missed `colors.py` (`__copy__`) |
| `psf__requests-1766` | 1 | 1.00 | 1.00 | **1.00** | Yes | Yes | No *(2 unrelated network tests)* | Not resolved (`exit=1`, 90 passed / 2 failed) | \$0.0839 | 192.4 s | Exact 1-line gold fix `qop="auth"` in `requests/auth.py:147`; 2 pre-existing `test_requests.py` failures |
| `pydata__xarray-3095` | 2 | 0.50 | 0.50 | 0.50 | Yes | Yes | **Yes** | **RESOLVED (1/1 F2P, 254 passed!)** | \$0.0927 | 57.0 s | Cleanly resolved on Attempt 1 (4 calls, \$0.0927) |

---

## 3. Generalization Analysis (Development vs Unseen Validation)

- **Patch generation & application generalized at 100% (`5/5` Dev, `5/5` Val -> `10/10` overall).**
- **Official resolution dropped from `3/5 (60%)` on Dev to `1/5 (20%)` on Validation (`4/10 [40%]` combined)**, directly tracking **GraphLox's retrieval drop from `100%` file recall on Dev to `50%` file recall on Validation** plus **2 container-level whole-suite exit-code confounders (`astropy-8707`, `psf-requests-1766`)**.
- Crucially, `django__django-13512` and `matplotlib__matplotlib-25479` prove that **GraphLox retrieval is NOT yet solved on unseen repositories/tasks**: when GraphLox fails to retrieve a required gold file (`admin/utils.py`, `colors.py`), even Claude Sonnet 5.6 produces an incomplete single-file fix.
