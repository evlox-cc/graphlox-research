"""GraphLox v3.2 — Isolated Post-Claude Bottleneck Corrections (Versioned Candidate).

Strictly separated, minimal fixes for confirmed root causes (RC-01 through RC-05),
preserving frozen v3.1 and all 41 protected research checksums untouched:
  - `swebench_evaluator.py`   (RC-01): Per-test fail_to_pass + regression SWE-bench evaluator.
  - `patch_safety_policy.py`  (RC-02): Safe test-file write policy preventing test_patch collisions.
  - `retrieval_fixes.py`      (RC-03, RC-04): Gallery/tools/stub attenuation, prod lex_norm,
                                              URL stripping, title boost, per-file-capped top-200 pool.
  - `planning_fixes.py`       (RC-05): Production-only affected_files + fallback completeness guard.
"""

from graphlox.product.v32_bottleneck_corrections.context_packer_v32 import V32BudgetedContextPacker
from graphlox.product.v32_bottleneck_corrections.patch_safety_policy import (
    PatchPolicyDecision,
    TestFileWriteMode,
    TestFileWritePolicy,
    is_test_file_path,
)
from graphlox.product.v32_bottleneck_corrections.planning_fixes import (
    filter_production_affected_files,
    should_enforce_multifile_completeness,
)
from graphlox.product.v32_bottleneck_corrections.retrieval_fixes import (
    V32RetrievalConfig,
    V32RetrievalRefiner,
)
from graphlox.product.v32_bottleneck_corrections.swebench_evaluator import (
    SWEBenchEvalResult,
    SWEBenchTestEvaluator,
    parse_test_outcomes,
    run_swebench_docker_eval_v32,
)
from graphlox.product.v32_bottleneck_corrections.v32_orchestrator import (
    V32CandidateOrchestrator,
    V32OrchestratorConfig,
)

V32_VERSION = "3.2.0"

__all__ = [
    "V32_VERSION",
    "PatchPolicyDecision",
    "SWEBenchEvalResult",
    "SWEBenchTestEvaluator",
    "TestFileWriteMode",
    "TestFileWritePolicy",
    "V32CandidateOrchestrator",
    "V32OrchestratorConfig",
    "V32RetrievalConfig",
    "V32RetrievalRefiner",
    "filter_production_affected_files",
    "is_test_file_path",
    "parse_test_outcomes",
    "run_swebench_docker_eval_v32",
    "should_enforce_multifile_completeness",
]
