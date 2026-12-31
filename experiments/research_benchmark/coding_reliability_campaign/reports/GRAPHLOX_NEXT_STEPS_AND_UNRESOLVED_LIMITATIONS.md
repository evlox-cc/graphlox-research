# GraphLox — Next Steps & Unresolved Limitations

**Date**: 2026-12-28

## 1. Unresolved Limitations (Honestly Recorded)

1. **Hosted Frontier-Model Evaluation Blocked (`HTTP 402`)**: OpenRouter account credits (`\$0.00`) prevented evaluating `anthropic/claude-sonnet-5.6` and `deepseek/deepseek-v3.2`. Local `qwen2.5-coder:7b` (`Q4_K_M`) fails `92.3%` (`12/13`) of cleanly applied patches on official SWE-bench tests, so true frontier-model downstream lift remains unmeasured.
2. **Single-Turn Context Coverage Ceiling (`13.2%` @ 2K, `21.7%` @ 4K across `N = 80`)**: Even with AST class/file drill-down, a single 2K-token static retrieval pass cannot cover all modified methods across 2–4 files in complex SWE-bench issues.
3. **4K `per_file_cap` Trade-Off**: Increasing `per_file_cap` from `0.38` (Frozen v2.8) to `0.48` (`v28-CR`) improved 2K coverage across all 80 tasks (`+1.0 pp` recall, `+2.0 pp` line coverage, `-7.4 pp` irrelevant ratio) but reduced 4K file recall by `-7.9 pp` (`54.5% -> 46.6%`).
4. **Graph Persistence Still Takes `~4.2 s` on 1-File Django Edit**: `IncrementalLexicalStore` cut total 1-file Django sync `10,145 ms -> 4,603 ms` (`2.20×`), with lexical sync now sub-second; the remaining `~4.2 s` is `RepoGraphStore.save()` rewriting all `126,920` SQLite graph edges.
5. **Local `7B` Paraphrasing in Verbatim `SEARCH/REPLACE`**: On Held-Out, `7B` paraphrased lines in `<<<SEARCH` on `4/5` tasks, causing `P3` (`1/5` applied) to trail `P1` (`3/5` applied) on Held-Out even though `P3` led `6/15` vs `1/15` on Dev+Val.

## 2. Concrete Evidence-Backed Next Steps

1. **Keep AST Drill-Down (`RC-CODE-02A`) + `RC-CODE-01A` + `IncrementalLexicalStore` (`RC-11`), Revert 4K `per_file_cap` to `0.38`**: Preserves Frozen `v2.8`'s `54.5%` 4K file recall while keeping `v28-CR`'s 2K line-coverage boost and `2.20×` faster incremental sync.
2. **Fund OpenRouter Credits (`~\$20`) & Run Frontier-Model Paired Evaluation**: Run the already-verified `openrouter_campaign_runner.py` with `anthropic/claude-sonnet-5.6` and `deepseek/deepseek-v3.2` comparing `BM25` vs `GraphLox` at `4,000` tokens (and multi-turn MCP tool loop) using official SWE-bench `test_patch` Docker tests.
3. **Evaluate GraphLox Inside a Multi-Turn MCP Agent Loop**: Let the coding agent call `graphlox_context` -> inspect exact symbol bodies via `graphlox_node` / `graphlox_affected` -> emit structured edits -> run tests, instead of forcing a single 2K-token static prompt.
4. **Delta SQLite Upserts in `RepoGraphStore.save()`**: Apply the same per-file delta SQLite transaction pattern we proved in `IncrementalLexicalStore` to `RepoGraphStore.save()`, cutting 1-file Django sync from `4.6 s` to **`< 1.0 s`**.
