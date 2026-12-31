# Development Split Results (`N = 5` Tasks)

**Experiment:** `claude_sonnet_56_evaluation`  
**Workflow:** Frozen GraphLox `v3.1` Combined (`3.1.0-ctx-exp1-combined`)  
**Model:** `claude-sonnet-5-6` (Anthropic Messages API)  
**Raw Summary:** `experiments/research_benchmark/claude_sonnet_56_evaluation/development_summary.json`  
**Raw CSV:** `experiments/research_benchmark/claude_sonnet_56_evaluation/development_results.csv`

---

## 1. Aggregate Development Metrics (`N = 5`, 4 Multi-File Tasks)

| Metric | Measured Value |
|---|---:|
| Issue Analysis JSON Valid | **5 / 5 (100.0%)** |
| Exploration Gold-File Recall | **100.0%** (`9 / 9` gold files retrieved) |
| Plan JSON Valid (`plan_parse_ok`) | 2 / 5 (40.0%) *(3 hit `max_tokens` during verbose JSON planning; fallback still verified real files)* |
| Plan Gold-File Recall | **90.0%** (`8 / 9` gold files) |
| Multi-File Plan Complete (of 4 multi-file tasks) | **3 / 4 (75.0%)** |
| **Valid Patches Generated** | **5 / 5 (100.0%)** |
| **Applied Patches (`git apply`)** | **5 / 5 (100.0%)** |
| **Mean Patch Gold-File Coverage** | **100.0%** (`9 / 9` gold files patched!) |
| **Multi-File Patch Completeness (of 4)** | **4 / 4 (100.0%)** |
| **Existing Base-Repo Tests Passed** | **3 / 5 (60.0%)** |
| Official SWE-bench Docker Executed | **5 / 5 (100.0%)** |
| **Official `fail_to_pass` Resolved** | **3 / 5 (60.0%)** |
| Mean API Calls / Task | 4.20 |
| Mean Input / Output Tokens (clean) | 14,877.0 / 7,422.4 |
| Clean Split Cost / Mean per Task | **\$0.5199** (`\$0.1040` / task; `\$0.5963` incl. pre-fix diagnostic) |
| Mean Wall Latency / Task | **97.7 s** |

---

## 2. Per-Task Development Outcomes

| Task ID | Gold Files (`N`) | FRec | PlanRec | PatchCov | Valid | Applied | Existing Tests | Official `fail_to_pass` | Clean Cost | Latency | Notes |
|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|
| `django__django-16256` | 2 | 1.00 | 0.50 | **1.00** | Yes | Yes | No *(new test module not in base)* | **RESOLVED (9/9 F2P, 64/64 tests OK)** | \$0.1406 | 83.3 s | Patched both `related_descriptors.py` + `contenttypes/fields.py` |
| `matplotlib__matplotlib-24870` | 2 | 1.00 | 1.00 | **1.00** | Yes | Yes | **Yes (65/65)** | **RESOLVED (1/1 F2P, 66/66 tests OK)** | \$0.1188 | 82.6 s | Completeness check caught missing `contour.py` on Att 0 -> fixed on Att 2! |
| `pydata__xarray-3993` | 2 | 1.00 | 1.00 | **1.00** | Yes | Yes | No *(5 pre-existing container errs)* | Not resolved (`exit=1`) | \$0.1152 | 251.5 s | Patched both `dataarray.py` + `dataset.py`; 0 `integrate` failures, 5 unrelated `test_dataset.py` failures |
| `pytest-dev__pytest-8399` | 2 | 1.00 | 1.00 | **1.00** | Yes | Yes | **Yes** | **RESOLVED (1/1 F2P OK)** | \$0.0670 | 33.3 s | Clean 1-shot 2-file fix (`python.py` + `unittest.py`) in 3 calls |
| `scikit-learn__scikit-learn-10297` | 1 | 1.00 | 1.00 | **1.00** | Yes | Yes | **Yes (28/28)** | Not resolved (`test_patch` conflict) | \$0.0782 | 38.0 s | Correct `ridge.py` fix, but Claude's edit to `test_ridge.py:589` collided with official `test_patch` |

---

## 3. Pilot Inspection Highlight (Phase 4 & Phase 5)

Running `django__django-16256` as a single-task pilot first proved critical: it caught the `claude-sonnet-5-6` adaptive-thinking token-budget exhaustion (`\$0.0764` diagnostic cost) before spending budget on the remaining 9 tasks, and after fixing only the isolated adapter (`effort="low"`, `+2048` headroom), the very same pilot resolved all 64 official Django tests in `83.3 s` for `\$0.1406`.
