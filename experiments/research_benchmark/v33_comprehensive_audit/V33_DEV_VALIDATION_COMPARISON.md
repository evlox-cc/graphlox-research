# GraphLox v3.3 — Development vs Validation Comparison (`v3.1` vs `v3.2` vs `v3.3`)

**Raw Evidence:** `experiments/research_benchmark/v33_comprehensive_audit/v33_3way_retrieval_and_context_raw.json`  
**Split Governance:** Development (`N = 5`) was the tuning split; Validation (`N = 5`) was **diagnostic only** (zero tuning against Validation). 40-task Held-Out set **UNTOUCHED**.  
**Statistical Caveat:** **`N = 5` per split (`N = 10` total) — NO statistical significance is claimed.**

---

## 1. Split-Level Summary (Final Serialized Prompt, `Step 2 <= 2,600`, `Step 3 <= 3,700`)

| Metric | DEV `v3.1` | DEV `v3.2` | **DEV `v3.3`** | VAL `v3.1` | VAL `v3.2` | **VAL `v3.3`** | Generalized Dev→Val? |
|---|---:|---:|---:|---:|---:|---:|---|
| **Ranked Recall** | 100.0% | 100.0% | **100.0%** | 50.0% | **100.0%** | **100.0%** | **Yes** (`+50 pp` vs `v3.1`) |
| **MRR** | 0.800 | 0.800 | **0.867** | 0.450 | 0.467 | **0.590** | **Yes** (`+0.140` vs `v3.1`) |
| **Step 2 Gold-File Recall** | 100.0% | 100.0% | **100.0%** | 50.0% | **80.0%** | 70.0% | Partial (`-10 pp` vs `v3.2`) |
| **Final Gold-File Recall** | 100.0% | 100.0% | **100.0%** | 50.0% | **70.0%** | **70.0%** | **Yes** (`+20 pp` vs `v3.1`) |
| **Final Gold-Symbol Recall** | 64.5% | 60.5% | **75.0%** | 67.5% | 57.5% | **80.0%** | **Yes** (`+12.5 pp` vs `v3.1`, `+22.5 pp` vs `v3.2`) |
| **Final Gold-Line Coverage** | 24.2% | 16.9% | **28.4%** | 41.3% | 40.5% | **49.6%** | **Yes** (`+8.3 pp` vs `v3.1`, `+9.1 pp` vs `v3.2`) |
| **Target Fn Completeness** | 26.3% | 20.3% | **35.6%** | 35.4% | 35.2% | **45.8%** | **Yes** (`+10.4 pp` vs `v3.1`, `+10.6 pp` vs `v3.2`) |
| **Relevant Prod Tokens** | 1,301 | 1,059 | **1,573** | 698 | 643 | **840** | **Yes** (`+20.3%` vs `v3.1`, `+30.6%` vs `v3.2`) |
| **Irrelevant Token Ratio** | **45.3%** | 51.7% | 50.0% | 73.3% | 74.5% | **69.2%** | Mixed (`-4.1 pp` Val, `+4.7 pp` Dev vs `v3.1`) |
| **Test-Code Token Ratio** | 12.3% | 10.6% | **2.1%** | 11.9% | 12.5% | **2.1%** | **Yes** (`-10 pp` on both splits!) |
| **Duplicate Token Ratio** | 5.8% | **2.1%** | 12.3% | 12.3% | **8.5%** | 8.6% | Mixed (higher on Dev) |
| **Step 2→3 Dropped Prod Files** | 0.0 | 0.0 | **0.0** | 0.2 | 0.2 | **0.0** | **Yes** (`0` dropped!) |
| **Contains Req Impl (`ImplOK`)** | 2 / 5 | 2 / 5 | **4 / 5** | 1 / 5 | 2 / 5 | **3 / 5** | **Yes** (`7/10` vs `3/10` `v3.1`, `4/10` `v3.2`) |
| **Mean Step 2 Latency (ms)** | 4,378 | 5,302 | **2,878** | 3,556 | 3,681 | **2,468** | **Yes** (`1.5×` faster!) |
| **Budget Compliance** | 5 / 5 | 5 / 5 | **5 / 5** | 5 / 5 | 5 / 5 | **5 / 5** | **Yes** (100%) |

---

## 2. Per-Task Comparison Table (Final Serialized Prompt)

| Split | Task ID | `FRec` (`3.1 / 3.2 / 3.3`) | `Sym` (`3.1 / 3.2 / 3.3`) | `GLine` (`3.1 / 3.2 / 3.3`) | `RelTok` (`3.1 / 3.2 / 3.3`) | `Irrel` (`3.1 / 3.2 / 3.3`) |
|---|---|---|---|---|---|---|
| DEV | `django__django-16256` | 1.00 / 1.00 / **1.00** | 0.62 / 0.62 / **0.75** | **0.29** / 0.00 / 0.00 | 1418 / 1106 / **1824** | 0.37 / 0.46 / **0.35** |
| DEV | `matplotlib__matplotlib-24870` | 1.00 / 1.00 / **1.00** | **0.40 / 0.40** / 0.20 | **0.11 / 0.11** / 0.05 | **1109** / 825 / 542 | **0.45** / 0.56 / 0.85 |
| DEV | `pydata__xarray-3993` | 1.00 / 1.00 / **1.00** | 1.00 / 1.00 / **1.00** | **0.72** / 0.64 / 0.26 | **2575** / 2303 / 1910 | **0.21** / 0.26 / 0.40 |
| DEV | `pytest-dev__pytest-8399` | 1.00 / 1.00 / **1.00** | 0.20 / 0.00 / **0.80** | 0.00 / 0.00 / **0.98** | 1145 / 800 / **2145** | **0.36** / 0.48 / 0.40 |
| DEV | `scikit-learn__scikit-learn-10297` | 1.00 / 1.00 / **1.00** | 1.00 / 1.00 / **1.00** | 0.09 / 0.09 / **0.13** | 259 / 259 / **1443** | 0.87 / 0.83 / **0.51** |
| VAL | `astropy__astropy-8707` | 0.50 / 1.00 / **1.00** | 1.00 / 1.00 / **1.00** | 0.85 / **0.96** / 0.84 | 1751 / 1699 / **2196** | 0.42 / 0.44 / **0.34** |
| VAL | `django__django-13512` | 0.50 / 0.50 / **1.00** | 0.50 / 0.00 / **1.00** | 0.14 / 0.00 / **0.55** | 554 / 224 / **689** | 0.71 / 0.88 / **0.60** |
| VAL | `matplotlib__matplotlib-25479` | 0.00 / **0.50** / 0.00 | 0.50 / 0.50 / 0.50 | 0.00 / 0.00 / 0.00 | 0 / **294** / 0 | 1.00 / **0.85** / 1.00 |
| VAL | `psf__requests-1766` | 1.00 / 1.00 / **1.00** | 1.00 / 1.00 / **1.00** | 1.00 / 1.00 / **1.00** | 557 / 555 / **833** | 0.71 / 0.69 / **0.66** |
| VAL | `pydata__xarray-3095` | 0.50 / 0.50 / **0.50** | 0.38 / 0.38 / **0.50** | 0.08 / 0.06 / **0.09** | **626** / 445 / 484 | **0.83** / 0.88 / 0.86 |
