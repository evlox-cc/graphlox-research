# GraphLox — Next-Version Engineering & Research Roadmap (`v2.9+`)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28

Every item below is backed directly by measured evidence from this overnight campaign (no speculative features).

## Priority 1 — Complete Funded Frontier-Model Downstream Resolution Study
- **Evidence**: `v2.8` achieves statistically significant `+20.96 pp` to `+26.28 pp` recall gains over BM25 across `80` SWE-bench tasks (`12` repos), but paid frontier models (`anthropic/claude-sonnet-5.6`, `deepseek/deepseek-v3.2`) were blocked by OpenRouter HTTP 402 credits and local `7B` hit a `0/30` unified-diff floor.
- **Action**: Fund OpenRouter prepaid credits (~`$20`), then execute `openrouter_campaign_runner.py` across `development` (10), `validation` (10), and locked `final_heldout` (20) comparing `A_bm25_baseline` vs frozen `D_graphlox_v28` using the already-verified official SWE-bench `test_patch` Docker verifier.

## Priority 2 — Incremental Per-File Lexical Index Updates (`RC-11`)
- **Evidence**: 3-trial profiling showed `django/django` 1-file edit reparsed `1` file in the graph but spent **`10,145 ms`** rebuilding `hybrid_lexical.sqlite` from scratch.
- **Action**: Implement `HybridLexicalStore.update_files(changed_files, deleted_files, graph, repo_root)` using SQLite incremental `DELETE WHERE file_path IN (...)` + per-file `INSERT` + incremental DF counter delta. Target: cut 1-file Django sync from `10.15 s` to **`< 1.5 s`**.

## Priority 3 — Evidence-Backed Ranking Refinements (`RC-12`)
- **Evidence**: Our 40-task, 560-run ablation revealed:
  1. Disabling `literals` improved 4K recall by `+2.58 pp` (`55.17%`) because short/generic literals boosted noise.
  2. Disabling `hub_damping` improved 4K recall by `+1.87 pp` (`54.46%`) because core framework hubs (`query.py`, `dataset.py`) are frequent real bug targets at 4K.
  3. At `2,000` tokens, `no_graph_expansion` edged `v28_full` by `+0.83 pp`, suggesting `w_graph` at `<=2K` should be even lighter (`0.08–0.10`) while staying strong (`0.25–0.28`) at `>=4K`.
- **Action**: In an isolated `v2.9` candidate, restrict literal exact-match bonuses to high-specificity tokens (`len >= 6` or CLI flags/dotted paths/error names) and soften hub damping at `>= 4K` budgets; validate strictly via Dev → Val → new Held-Out protocol.

## Priority 4 — Structured Search/Replace Edit Interface for Agent Product Workflows
- **Evidence**: `14/30` (`46.7%`) of local 7B runs failed raw unified-diff hunk-header arithmetic (`@@ -old,count +new,count @@`), and `14/30` failed `git apply` line-offset matching even with `100%` gold-file recall.
- **Action**: Keep frozen Spec 37 raw-diff mode strictly unchanged for research compatibility, while providing a product-layer `SearchReplacePatchInterface` (`file_path`, verbatim `search_block`, `replace_block`) paired with `CandidateV28ContextPacker`'s clean verbatim `SOURCE (lines S-E):` blocks.

## Priority 5 — Polyglot Live Benchmark & Head-to-Head Graphify Evaluation
- **Evidence**: All `80` SWE-bench Verified tasks are Python, and `graphify` was not installed locally.
- **Action**: Add a multi-language retrieval benchmark (`TypeScript`, `Go`, `Rust`, `Java`) and install `graphify` in an isolated test venv for a fair, exact-token-budget head-to-head empirical comparison.
