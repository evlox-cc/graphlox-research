# GraphLox v3.3 Configuration — System B (`graphlox_v33`)

- **Arm Name:** `graphlox_v33`
- **Frozen Release:** `v3.3.0-rc1` (`src/graphlox/product/v33_engineering_campaign/`)
- **Manifest Verified:** `experiments/research_benchmark/v33_comprehensive_audit/V33_FROZEN_MANIFEST.json` (**`9 / 9 OK`** pre-run & post-run)
- **Active Retrieval & Context Pipeline (`V33OrchestratorConfig`):**
  - `exploration_token_budget = 2,600`
  - `plan_expansion_budget = 1,100` (`total Step 3 budget = 3,700`)
  - `plan_max_tokens = 900`
  - `implement_max_tokens = 1,280`
  - `max_revisions = 2` (up to 3 implementation attempts)
  - `V33RetrievalRefiner`: `wide_lexical_top_k=220`, `max_rank_units_per_file=2`, `max_intra_symbols_per_file=6`, `capped_pool_size=96`, non-prod (`0.25`), `.pyi` stub (`0.35`), C-ext on Python task (`0.45`), `@deprecated` wrapper attenuation (`0.52`), AST `__init__.py` re-export resolution (`+0.24` scale), cross-file AST companion discovery (`+0.16` scale).
  - `AdaptiveDepthContextPackerV33`: production-first slot partitioning (`2–5` files adaptively), test-file demotion (`<= 10%` cap), docstring-trimmed AST callable spans.
  - `AdaptiveContextOrganizerV33`: `module.Class` lookup fix, companion reserve + Pass A missing-file guarantee (`DropProd = 0`), hard `<= 3,700` cap.
- **Model, Prompt, Patch Policy & Evaluator:** Identical to System A (`claude-sonnet-5-6`, frozen `_V31_IMPLEMENT_SYSTEM`, `PRODUCTION_ONLY_REJECT`, `run_swebench_docker_eval_v33`).
