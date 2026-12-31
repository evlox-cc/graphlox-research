# GraphLox — Complete Autonomous Overnight Research & Engineering Final Report

**Campaign ID**: `graphlox_overnight_20261228`  
**Date**: 2026-12-28  
**Project**: GraphLox — Local-First, Dependency-Aware Repository Intelligence & Context Optimization Engine  
**Frozen Candidate**: `v28-research-candidate-01` (`2.8.0-rc1`)  
**Final Campaign Classification**: **`PARTIAL — BUDGET LIMITED`** *(Retrieval, engineering, ablation, scalability, statistical, and local Ollama + official Docker tracks 100% COMPLETE; OpenRouter paid frontier-model track `BLOCKED — BILLING (HTTP 402)`)*

---

## 1. Research Questions & Evidence-Backed Answers

| Research Question | Evidence-Backed Answer | Supporting Artifacts |
|---|---|---|
| **RQ1**: Does GraphLox retrieve more relevant code context than BM25 across diverse repositories? | **YES (Statistically Significant across 12 repositories & 80 tasks)**. Frozen `v2.8` achieves **`54.5%` file recall** (`80.0%` hit rate, `0.353` F1) at 4K vs BM25 `33.5%` (`+20.96 pp`, `p_holm = 2.91e-03`) and **`36.1%` at 1K** vs BM25 `13.2%` (`+22.89 pp`, `p_holm = 1.74e-05`). Wins or ties BM25 on **12/12 repositories**. Verified on locked **40-task Held-Out** (`p_holm = 0.0065` at 1K, `0.0443` at 4K). | `GRAPHLOX_RETRIEVAL_BENCHMARK_REPORT.md`, `GRAPHLOX_FINAL_HELDOUT_REPORT.md`, `GRAPHLOX_STATISTICAL_ANALYSIS.md` |
| **RQ2**: Does GraphLox improve end-to-end coding-agent task resolution? | **UNPROVEN / INCONCLUSIVE**. On `30` local `qwen2.5-coder:7b` (`Q4_K_M`) runs with official SWE-bench `test_patch` Docker verification across `10` repos, `v2.8` doubled file recall (`45.83%` vs BM25 `23.33%`), yet **all arms solved `0/10` tasks** due to 7B raw unified-diff hunk/application failure (`28/30`). Frontier hosted models (`Claude Sonnet`, `DeepSeek V3.2`) were **`BLOCKED — BILLING (HTTP 402)`**. | `GRAPHLOX_MODEL_EVALUATION_REPORT.md`, `GRAPHLOX_PATCH_AND_TEST_DIAGNOSIS.md`, `GRAPHLOX_OPENROUTER_COST_LEDGER.md` |
| **RQ3**: Does GraphLox reduce context token consumption while preserving coverage? | **YES (`4×` Context-Budget Efficiency)**. At **`1,000` tokens**, `v2.8` (`36.1%` recall, `0.354` F1) outperforms conventional BM25 at **`4,000` tokens** (`33.5%` recall, `0.230` F1), with **100.0% exact `tiktoken` budget compliance** across all `1,600` runs. | `GRAPHLOX_RETRIEVAL_BENCHMARK_REPORT.md` |
| **RQ4**: What is the latency, memory, and storage overhead across repository scales? | **Warm Queries Faster Than BM25**. On `django/django` (`2,590` files, `126,920` edges), `v2.8` warm query is **`69.4 ± 1.9 ms`** vs BM25 `73.0 ms`, v2.7 `126.2 ms`, and v2.6 `734.6 ms` (`10.6×` speedup over v2.6), with **`529 MB` peak RSS** and **`85 MB` SQLite storage**. Known bottleneck: 1-file edit lexical rebuild (`10.15 s` on Django, `RC-11`). | `GRAPHLOX_SCALABILITY_AND_PERFORMANCE.md` |
| **RQ5**: Which GraphLox components genuinely drive retrieval gains? | **Diversity Packing (`+17.92 pp` @ 4K) + Cross-File Graph Expansion (`+4.29 pp` @ 4K) + v2.8 Attenuations (`+3.12 pp` @ 2K, `+1.25 pp` @ 4K)**. Honest negative ablation: `no_literals` (`+2.58 pp`) and `no_hub_damping` (`+1.87 pp`) slightly improved 4K recall (`RC-12`, deferred to v2.9). | `GRAPHLOX_ABLATION_STUDY.md` |

---

## 2. Evolution Across GraphLox Versions (`N = 80` Tasks, `12` Repositories)

| Version | 1K Recall / F1 | 2K Recall / F1 | 4K Recall / F1 | 8K Recall / F1 | 4K Symbol Recall | Django Warm Query (3-Trial) |
|---|---:|---:|---:|---:|---:|---:|
| Conventional BM25 | 13.2% / 0.159 | 22.7% / 0.203 | 33.5% / 0.230 | 48.5% / 0.217 | 21.8% | 73.0 ms |
| GraphLox v2.6 (Unmodified) | 12.0% / 0.117 | 14.8% / 0.105 | 23.8% / 0.111 | 32.8% / 0.105 | 15.5% | 734.6 ms |
| GraphLox v2.7 (Unmodified) | 29.1% / 0.287 | 36.4% / 0.296 | 51.1% / 0.331 | 55.2% / 0.308 | 32.8% | 126.2 ms |
| **GraphLox v2.8 (Frozen RC1)** | **36.1% / 0.354** | **40.0% / 0.321** | **54.5% / 0.353** | **59.5% / 0.333** | **34.1%** | **69.4 ms** |

---

## 3. Complete Index of All 19 Campaign Reports

All reports are saved under `experiments/research_benchmark/overnight_full_campaign/reports/`:

1. `GRAPHLOX_OVERNIGHT_EXECUTIVE_SUMMARY.md`
2. `GRAPHLOX_FORENSIC_AUDIT.md`
3. `GRAPHLOX_ROOT_CAUSE_REGISTER.md`
4. `GRAPHLOX_DATASET_MANIFEST.md`
5. `GRAPHLOX_OPENROUTER_COST_LEDGER.md`
6. `GRAPHLOX_RETRIEVAL_BENCHMARK_REPORT.md`
7. `GRAPHLOX_GRAPHIFY_COMPARISON.md`
8. `GRAPHLOX_MODEL_EVALUATION_REPORT.md`
9. `GRAPHLOX_PATCH_AND_TEST_DIAGNOSIS.md`
10. `GRAPHLOX_DEVELOPMENT_FIX_LOG.md`
11. `GRAPHLOX_VALIDATION_REPORT.md`
12. `GRAPHLOX_FINAL_HELDOUT_REPORT.md`
13. `GRAPHLOX_ABLATION_STUDY.md`
14. `GRAPHLOX_SCALABILITY_AND_PERFORMANCE.md`
15. `GRAPHLOX_STATISTICAL_ANALYSIS.md`
16. `GRAPHLOX_LIMITATIONS_AND_NEGATIVE_RESULTS.md`
17. `GRAPHLOX_REPRODUCIBILITY_GUIDE.md`
18. `GRAPHLOX_NEXT_VERSION_ROADMAP.md`
19. `GRAPHLOX_FINAL_RESEARCH_REPORT.md` (this document)

Checkpoint report: `checkpoints/CHECKPOINT_01.md`.

---

## 4. Research Integrity & Safety Sign-Off

- **Frozen Algorithms & Specs**: `11 / 11` protected checksums verified intact at start, checkpoints, and completion (`ADCO v1.1`, `ADCO v1.2.1`, `Spec 37`, frozen Phase 4 datasets, `v2.6`, `v2.7` untouched).
- **Split Separation**: Strict `20` Dev / `20` Validation / `40` Held-Out separation enforced; `v28-research-candidate-01` frozen by SHA-256 prior to single-shot Held-Out evaluation.
- **Billing & Secrets**: Zero API keys written to files/logs; paid OpenRouter execution halted immediately upon HTTP 402 (`$0.000003` campaign spend; `$0.00` credits purchased).
- **Git Discipline**: Zero commits or staging performed automatically.
