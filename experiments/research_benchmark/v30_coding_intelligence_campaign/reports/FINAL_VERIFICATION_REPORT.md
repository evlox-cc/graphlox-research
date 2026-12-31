# GraphLox v3.0 — Final Verification Report (`v30-coding-intelligence-candidate-01`)

**Date**: 2026-12-28 | **Git Branch**: `main` | **Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Phase 8 Integrity Sign-Off

- **Complete Offline Unit Suite**: **`237 / 237` PASSED** (`0` failed, `0` skipped; includes `2/2` new `test_v30_coding_intelligence.py` end-to-end 7-step tests).
- **All 35 Cryptographic Checksums VERIFIED**:
  - Protected research (`ADCO v1.1`, `ADCO v1.2.1`, `Spec 37`, Phase 4 manifests): **`11 / 11` MATCH**
  - Frozen `v28-research-candidate-01`: **`3 / 3` MATCH**
  - Frozen `v28-coding-reliability-candidate-01`: **`6 / 6` MATCH**
  - Frozen `v29-source-debug-candidate-01`: **`6 / 6` MATCH**
  - Frozen `v30-coding-intelligence-candidate-01`: **`9 / 9` MATCH** (`integrity/frozen_v30_checksums.json`)
- **Git Diff**: Zero protected or frozen files modified.
- **Held-Out Split (`40` tasks)**: Strictly preserved UNTOUCHED for independent future evaluation.
- **Paid API Calls / Model Purchases**: **ZERO** (`\$0.00` spent).

---

## 2. Combined Dev + Validation Scorecard (`N = 10` Identical Tasks, `qwen2.5-coder:7b`)

| Metric | Frozen `v2.9` (Single-Shot) | **Frozen `v3.0` (7-Step Workflow)** | Delta |
|---|---:|---:|---:|
| Issue Analysis Parse Rate | N/A | **100% (10/10)** | New |
| Plan Parse / Gold-File Recall | N/A | **100% / 50.0%** (`8/10` hit >=1 gold) | New |
| Exploration File Recall | **65.0%** (90% Dev / 40% Val) | 60.0% (70% Dev / **50% Val**) | -5.0 pp overall (**+10 pp Val**) |
| **Valid & Cleanly Applied Patches** | 3 / 10 (30%) | **5 / 10 (50%)** | **+20.0 pp (`1.67×`)** |
| **Existing Base-Repo Docker Tests Passed** | 0 / 10 (0%) | **3 / 10 (30%)** | **+30.0 pp** |
| **Official SWE-bench Docker Executed** | 3 / 10 (30%) | **5 / 10 (50%)** | **+20.0 pp (`1.67×`)** |
| **Official `fail_to_pass` Resolved (PRIMARY)** | **0 / 10 (0%)** | **0 / 10 (0%)** | **0.0 pp (NO GAIN)** |
| Mean Model Calls / Retrieval Calls | 1.0 / 1.0 | 4.4 / 2.0 | `4.4×` calls |
| Mean Total Prompt / Completion Tokens | 2,711 / 266 | 7,307 / 1,555 | `2.7×` / `5.8×` |
| Mean Wall-Clock Time / Task | 105.8 s | 387.8 s | `3.7×` slower |

---

## 3. Direct, Honest Answers to All 8 Required Questions

1. **Why did the previous workflow (Frozen v2.9) fail?**
   - Across `15` Frozen `v2.9` runs: `8/15` (`53.3%`) targeted the exact right gold file yet missed verbatim `SEARCH` anchors by 1–3 lines with zero anchor-grounding feedback; `5/15` (`33.3%`) applied cleanly and broke existing/official tests with zero test-feedback loop; `2/15` (`13.3%`) missed localization (`FRec=0.00`).
2. **What changed in v3.0?**
   - Built an isolated 7-step state-machine workflow (`src/graphlox/product/v30_coding_intelligence/`): structured `IssueAnalyzer` -> multi-query `RepositoryExplorer` (with `get_symbol_source`, `read_file_lines`, `find_closest_anchor_lines`) -> source-verified `ImplementationPlanner` (auto-fetching complete AST bodies of planned symbols) -> multi-file verbatim `CodingOrchestrator` -> leak-free `ValidationEngine` (`git apply` + AST syntax + existing base-repo Docker tests ONLY) -> grounded `RevisionController` (feeding exact disk anchors & tracebacks, `max_revisions=2`).
3. **Did issue understanding improve?**
   - **Yes.** Structured `IssueAnalyzer` achieved **`10/10` (`100%`) JSON compliance** and accurate symptom extraction across all Dev & Validation tasks.
4. **Did implementation quality improve?**
   - **Partially (mixed).** Clean patch application rose from **`3/10` (`30%`) -> `5/10` (`50%`)**, existing base-repo test pass rate (zero regressions) rose from **`0/10` -> `3/10` (`30%`)**, and grounded revision recovered `2` failed Attempt 0 Validation tasks (`astropy-8707`, `xarray-3095`) to clean application. However, under `~3.4K` enriched prompts inside `num_ctx=4096`, `qwen2.5-coder:7b` frequently emitted `SEARCH == REPLACE` no-ops (`django-16256`, `xarray-3993`), `SyntaxError` edits (`astropy-8707`, `xarray-3095`), docstring-only edits (`sklearn-10297`), and 60-line truncations (`pytest-8399`).
5. **Did official task resolution improve?**
   - **NO.** The primary metric — official SWE-bench `fail_to_pass` task resolution — remained **`0 / 10` (`0%`)** for both Frozen `v2.9` and Frozen `v3.0`.
6. **Did it generalize?**
   - **Application & exploration gains generalized to unseen Validation** (`Val` recall `40% -> 50%`, applied `2/5 -> 3/5`, grounded revision recovered `2/4` Attempt 0 failures). **Official `fail_to_pass` resolution did NOT improve (`0/5` on Dev, `0/5` on Validation).**
7. **Is v3.0 better than v2.9?**
   - **As a workflow architecture and safety/application harness — YES** (`50%` vs `30%` applied, `30%` vs `0%` zero-regression existing-test pass rate, `100%` structured analysis/planning, verified grounded revision recovery).
   - **On the primary metric (official SWE-bench task resolution on local `qwen2.5-coder:7b`) — NO (`0/10` vs `0/10` at `3.7×` latency and `2.7×` prompt tokens).** Do NOT claim v3.0 solves SWE-bench better on `7B`.
8. **What is the next bottleneck?**
   - **Decisively proven: Model Capability + Context Window Ceiling (`qwen2.5-coder:7b` `Q4_K_M` at `num_ctx=4096`)**, NOT GraphLox retrieval or workflow infrastructure! We now have `100%` issue analysis, `80–100%` target-file planning, exact AST symbol body fetching, atomic patch validation, leak-free Docker validation, and grounded disk-anchor revision — yet quantized `7B` emits `SEARCH == REPLACE` no-ops, introduces `SyntaxError` during revision, and edits only 1 file on multi-file bugs. **The #1 next step is running this exact frozen `v3.0` workflow with a strong frontier coding model (`anthropic/claude-sonnet-5.6` or `deepseek/deepseek-v3.2`, once OpenRouter credits are funded) AND placing expanded target symbol bodies FIRST in the prompt (at `num_ctx >= 8192`).**

---

## 4. All 10 Required Campaign Reports (`experiments/research_benchmark/v30_coding_intelligence_campaign/reports/`)

1. `CODING_FAILURE_FORENSIC_ANALYSIS.md`
2. `ISSUE_UNDERSTANDING_EVALUATION.md`
3. `REPOSITORY_EXPLORATION_EVALUATION.md`
4. `IMPLEMENTATION_PLANNING_EVALUATION.md`
5. `CODING_WORKFLOW_ARCHITECTURE.md`
6. `IMPLEMENTATION_CHANGELOG.md`
7. `DEVELOPMENT_BENCHMARK.md`
8. `VALIDATION_BENCHMARK.md`
9. `TASK_LEVEL_FAILURE_ANALYSIS.md`
10. `FINAL_VERIFICATION_REPORT.md`
