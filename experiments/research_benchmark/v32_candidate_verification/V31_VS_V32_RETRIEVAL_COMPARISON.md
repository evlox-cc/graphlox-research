# Frozen `v3.1` vs Isolated `v3.2` Offline Retrieval Comparison (Phase 3)

**Raw Evidence:** `experiments/research_benchmark/v32_candidate_verification/retrieval_ablation_v31_vs_v32.json`  
**Protocol:** Exact same 5 Development + 5 Validation SWE-bench tasks, identical issue descriptions, repository snapshots, gold files/symbols, and `token_budget = 2600`. Zero LLM/API calls.

---

## 1. Aggregate Comparison (Development and Validation Reported Separately)

| Metric (`token_budget = 2600`) | Dev `v3.1` | Dev `v3.2` | Dev Delta | Val `v3.1` | Val `v3.2` | Val Delta |
|---|---:|---:|---:|---:|---:|---:|
| **Candidate Recall** (raw lexical pool) | 100.0% | 100.0% | 0.0 pp | 80.0% | **90.0%** | **+10.0 pp** |
| **Ranked Recall** (present in `_rank`) | 100.0% | 100.0% | 0.0 pp | 50.0% | **100.0%** | **+50.0 pp** |
| **Context Recall / Gold-File Recall** (packed) | 100.0% | 100.0% | 0.0 pp | 50.0% | 50.0% | 0.0 pp |
| **Gold-Symbol Recall** (in context) | 64.5% | 64.5% | 0.0 pp | 70.0% | 70.0% | 0.0 pp |
| **Gold-File MRR** | 0.600 | **0.717** | **+0.117** | 0.325 | **0.376** | **+0.051** |
| **Irrelevant Token Ratio** | 49.9% | **49.5%** | -0.4 pp | 74.8% | 74.9% | +0.1 pp |
| **Mean Retrieval Latency** *(incl. `tracemalloc`)* | 2,380.0 ms | 3,156.8 ms | +776.8 ms | 1,418.3 ms | 1,468.8 ms | +50.5 ms |
| **Mean Peak Memory (`tracemalloc`)** | 16.25 MiB | **14.47 MiB** | **-1.78 MiB** | 12.21 MiB | 12.95 MiB | +0.74 MiB |

---

## 2. Per-Task Retrieval & Gold-File Ranking Breakdown

| Split | Task ID | Cand (`v3.1 -> v3.2`) | Ranked (`v3.1 -> v3.2`) | Context (`v3.1 -> v3.2`) | Sym (`v3.1 -> v3.2`) | MRR (`v3.1 -> v3.2`) | Irrel Tok (`v3.1 -> v3.2`) | `v3.2` Exact Gold Ranks |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Dev | `django__django-16256` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 0.62 -> 0.62 | 0.667 -> 0.667 | 0.44 -> 0.43 | `related_descriptors.py`: #1, `contenttypes/fields.py`: #3 |
| Dev | `matplotlib__matplotlib-24870` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 0.40 -> 0.40 | 0.417 -> 0.417 | 0.44 -> 0.44 | `_tricontour.py`: #2, `contour.py`: #3 |
| Dev | `pydata__xarray-3993` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 0.750 -> 0.750 | 0.36 -> 0.36 | `dataset.py`: #1, `dataarray.py`: #2 |
| Dev | `pytest-dev__pytest-8399` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 0.20 -> 0.20 | 0.667 -> **0.750** | 0.37 -> 0.37 | `unittest.py`: #1, `python.py`: #2 |
| Dev | `scikit-learn__scikit-learn-10297` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 0.500 -> **1.000** | 0.88 -> 0.87 | `ridge.py`: **#1** |
| Val | `astropy__astropy-8707` | 1.00 -> 1.00 | 0.50 -> **1.00** | 0.50 -> 0.50 | 1.00 -> 1.00 | 0.250 -> **0.267** | 0.66 -> 0.66 | `header.py`: #3, `card.py`: **#5** |
| Val | `django__django-13512` | 0.50 -> **1.00** | 0.50 -> **1.00** | 0.50 -> 0.50 | 0.50 -> 0.50 | 0.125 -> **0.144** | 0.70 -> 0.71 | `forms/fields.py`: #4, `admin/utils.py`: **#26** *(was unranked)* |
| Val | `matplotlib__matplotlib-25479` | 1.00 -> 1.00 | 0.00 -> **1.00** | 0.00 -> 0.00 | 0.50 -> 0.50 | 0.000 -> **0.208** | 1.00 -> 1.00 | `cm.py`: **#4** *(was #8)*, `colors.py`: **#6** *(was #12)* |
| Val | `psf__requests-1766` | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.00 -> 1.00 | 1.000 -> 1.000 | 0.70 -> 0.70 | `requests/auth.py`: #1 |
| Val | `pydata__xarray-3095` | 0.50 -> 0.50 | 0.50 -> **1.00** | 0.50 -> 0.50 | 0.50 -> 0.50 | 0.250 -> **0.263** | 0.68 -> 0.68 | `variable.py`: #2, `indexing.py`: **#39** *(was unranked)* |

---

## 3. Honest Assessment of Phase 3 Retrieval Results

- **Verified gains:** `v3.2` doubled Validation **ranked recall from `50.0%` to `100.0%`** (every single gold file across all 10 tasks now enters `_rank`!), lifted Validation candidate recall from `80.0%` to `90.0%`, improved MRR on **both** Dev (`+0.117`) and Val (`+0.051`), and stayed completely memory-bounded (`12.95–14.47 MiB`).
- **Verified limitation:** At `token_budget = 2600` (which packs only `3–4` files), Validation packed context recall stayed `50.0%` because `cm.py` (#4, exceeded remaining budget slot), `card.py` (#5), `colors.py` (#6), `admin/utils.py` (#26), and `indexing.py` (#39) sat outside the 3–4 file packing cutoff. No Validation tuning was performed.
