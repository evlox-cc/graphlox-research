# GraphLox Overnight Campaign — Limitations, Negative Results & Open Risks

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28

Scientific integrity requires foregrounding every limitation, negative result, and blocked experiment prominently alongside positive gains.

## 1. Blocked Experiments (Honest Status Classification)

| Experiment Track | Status | Exact Reason |
|---|---|---|
| **OpenRouter Frontier Models** (`anthropic/claude-sonnet-5.6`, `deepseek/deepseek-v3.2`) | **`BLOCKED — BILLING (HTTP 402)`** | Account has `$0.00` available prepaid credits (`is_free_tier: true`). Very first real coding call (`astropy__astropy-13398`) returned HTTP 402 (`limit_source: openrouter_credits`). Stopped immediately (`$0.000003` campaign spend). |
| **Live Graphify Empirical Benchmark** | **`UNAVAILABLE LOCALLY`** | `graphify` package and CLI are not installed in this environment (`ModuleNotFoundError`). Provided source-verified architectural comparison instead; zero competitor metrics fabricated. |

## 2. Negative & Inconclusive Empirical Findings

1. **Zero Official SWE-bench Resolutions on Local 7B (`0 / 30` runs)**:
   - Even though `v2.8` doubled file recall over BM25 (`45.83%` vs `23.33%`) on the 10-repo Ollama evaluation, `qwen2.5-coder:7b` (`Q4_K_M`) resolved **`0/10` tasks across all three arms** (`BM25`, `v2.7`, `v2.8`) under authentic `test_patch` `fail_to_pass` Docker tests (`14/30` hunk arithmetic errors, `14/30` `git apply` failures, `2/30` test failures).
   - **Consequence**: We **cannot claim** from this campaign that GraphLox improves end-to-end SWE-bench task resolution yet. That hypothesis remains **unproven** until frontier-model evaluation is funded.
2. **v2.8 vs v2.7 Statistical Significance**:
   - While `v2.8` beats **BM25** (`p_holm = 1.74e-05` at 1K, `2.91e-03` at 4K) and **v2.6** (`p_holm = 1.46e-04` at 4K) with high statistical significance, `v2.8`'s retrieval recall gain over `v2.7` (`+3.4 pp` to `+7.0 pp` across `N = 80`) does **not** achieve Holm-Bonferroni significance (`p_holm = 0.0778` at 1K, `1.0` at 2K/4K/8K) because both share the BM25F lexical engine (`65–67` ties/80).
   - On the locked `40`-task Held-Out split at `4,000` tokens specifically, `v2.7` edged `v2.8` slightly (`58.0%` vs `56.4%`, `-1.6 pp`), while `v2.8` won Held-Out at `500`, `1,000`, `2,000`, and `8,000` tokens and cut warm latency by `40%`.
3. **Nuanced / Negative Ablation Findings (`RC-12`, 40 Tasks)**:
   - At `4,000` tokens, disabling `literals` (`no_literals`) raised recall `+2.58 pp` (`55.17%`), and disabling `hub_damping` (`no_hub_damping`) raised recall `+1.87 pp` (`54.46%`), suggesting literal weighting and hub damping need refinement in `v2.9`.
   - At `2,000` tokens, disabling `graph_expansion` slightly improved recall (`+0.83 pp`), showing graph expansion's strongest positive contribution occurs at `>= 4,000` tokens (`+4.29 pp` recall).
4. **Incremental Lexical Rebuild Bottleneck (`RC-11`)**:
   - On `django/django` (`2,590` files), modifying 1 file reparsed only `1` file in the graph (`files_reparsed = 1`), yet full `sync()` took `10.15 s` because `HybridLexicalStore.build_from_graph()` rebuilds the full lexical SQLite table on any corpus fingerprint change.
5. **Language Scope**:
   - All `80` SWE-bench Verified tasks are **Python** repositories. While GraphLox includes 13 additional polyglot structural adapters (`JS/TS/TSX, Go, Rust, Java, C, C++, C#, PHP, Ruby, Kotlin, Swift`), live multi-repo retrieval benchmarks in this campaign evaluated Python only.
6. **Hardware Constraint**:
   - Benchmarks ran on CPU-only Intel Core i9-9900K (16 GB RAM, no Metal GPU). Latency figures reflect CPU execution on this hardware.
