# Baseline Configuration — System A (`bm25`)

- **Arm Name:** `bm25`
- **Version Label:** `bm25_pure`
- **Implementation:** `explore_bm25_pure()` in `run_matched_v33_eval.py`, wrapping `V29DebugEngine.context(..., config_override=cfg_bm25)` on the existing indexed SQLite store (`experiments/research_benchmark/overnight_full_campaign/retrieval/indexes/<task_id>`).
- **Flags Disabled (strict pure lexical baseline):**
  - `enable_graph_expansion = False`
  - `enable_literals = False`
  - `enable_evidence_weighting = False`
  - `enable_hub_damping = False`
  - `enable_diversity_packing = False`
  - `enable_vendor_attenuation = False`
  - `enable_non_prod_attenuation = False`
  - Zero AST `__init__.py` re-export resolution, zero cross-file inheritance/delegation discovery, zero `@deprecated` wrapper attenuation.
- **Context Packing / Organization:** Block order preserved in score order (never alphabetical); passed into the **exact same** `AdaptiveContextOrganizerV33` (`total_budget = 3,700` tokens; Step 2 `<= 2,600` tokens).
- **Model & Adapter:** `claude-sonnet-5-6` via `BudgetGuardedAnthropicCaller` (`thinking={"type":"adaptive"}`, `output_config={"effort":"low"}`, `+2048` headroom, `temperature` omitted, `timeout=180s`).
- **Patch Policy & Evaluator:** `AtomicPatchSafetyPipelineV33(PRODUCTION_ONLY_REJECT)` + `ValidationEngine` + `run_swebench_docker_eval_v33`.
