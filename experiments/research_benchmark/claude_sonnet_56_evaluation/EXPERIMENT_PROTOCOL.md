# GraphLox — Hosted Coding Model Evaluation Protocol (Claude Sonnet 5.6)

**Experiment Directory:** `experiments/research_benchmark/claude_sonnet_56_evaluation/`  
**Date:** 2026-12-29  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Workflow Under Test:** Frozen GraphLox `v3.1` Combined (`3.1.0-ctx-exp1-combined`) — **0 bytes modified**  
**Hosted Provider / Model:** Anthropic Messages API (`https://api.anthropic.com/v1/messages`), strictly locked to `claude-sonnet-5-6` (no fallback, no assistant model)  
**Hard Budget Limit:** \$5.00 USD total campaign credits (enforced safe stop ceiling: **\$4.50 USD**, reserving \$0.50).

---

## 1. Research Question & Null Hypothesis

**Primary Research Question:** Does replacing local `qwen2.5-coder:7b` (`Q4_K_M`) with hosted Anthropic `claude-sonnet-5-6` on the **exact frozen GraphLox `v3.1` Combined pipeline** improve issue understanding, multi-file planning, patch validity/application, existing test success, and official SWE-bench `fail_to_pass` resolution?

**Experimental Control:** Every component of GraphLox `v3.1` Combined remains frozen and identical (`41 / 41` SHA-256 checksums verified before and after execution):
- Frozen `IssueAnalyzer`, `RepositoryExplorer`, `FiveTierContextOrganizer` (`preserve_primary_budget=True`, 5-tier context ordering), `MultiFilePlanner` (AST/graph dependency map + completeness check), `ValidationEngine` (isolated worktree `git apply` + `ast.parse` + base-repo tests ONLY), `RevisionController`, `V31CodingOrchestrator`.
- Identical token budgets: `exploration_token_budget = 2600`, `plan_expansion_budget = 1100`, `max_revisions = 2`, `implement_max_tokens = 1280` (visible text budget), `docker_timeout_s = 180`.
- Identical system prompts, user prompts, task descriptions, repository snapshots, Docker images, and official `run_official_swebench_docker_eval` verification.

---

## 2. Frozen Evaluation Splits (10 Tasks Total; Held-Out Untouched)

- **Development Split (5 tasks, executed first — Phase 4 pilot + Phase 6 remaining):**
  1. `django__django-16256` (2 gold files, 9 `fail_to_pass` tests)
  2. `matplotlib__matplotlib-24870` (2 gold files, 1 `fail_to_pass` test)
  3. `pydata__xarray-3993` (2 gold files, 2 `fail_to_pass` tests)
  4. `pytest-dev__pytest-8399` (2 gold files, 1 `fail_to_pass` test)
  5. `scikit-learn__scikit-learn-10297` (1 gold file, 1 `fail_to_pass` test)
- **Validation Split (5 unseen tasks, executed in Phase 7 with zero tuning after Development):**
  1. `astropy__astropy-8707` (2 gold files, 1 `fail_to_pass` test)
  2. `django__django-13512` (2 gold files, 3 `fail_to_pass` tests)
  3. `matplotlib__matplotlib-25479` (2 gold files, 2 `fail_to_pass` tests)
  4. `psf__requests-1766` (1 gold file, 6 `fail_to_pass` tests)
  5. `pydata__xarray-3095` (2 gold files, 1 `fail_to_pass` test)
- **Final Held-Out Split (40 tasks):** Strictly preserved **UNTOUCHED**.

---

## 3. Strict Evaluation & Integrity Rules

1. **Zero manual patch repair:** Generated patches are never hand-edited; every failure is preserved verbatim.
2. **Strict metric separation:** `valid_patch`, `applied_patch`, `existing_tests_passed`, and `resolved_official_f2p` are tracked and reported separately. A task counts as resolved **only** when `run_official_swebench_docker_eval` returns `resolved_official_f2p == True` (exit code `0` with official held-out `test_patch` applied).
3. **Zero secret exposure:** `ANTHROPIC_API_KEY` is loaded only from git-ignored `.env.local` in shell and scrubbed via `CredentialRedactor`; never written to logs, JSON, CSV, or reports.
4. **No tuning after Development:** Validation was executed immediately using the identical frozen configuration and adapter.
