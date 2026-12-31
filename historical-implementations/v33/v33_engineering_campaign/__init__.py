"""GraphLox v3.3 — Isolated Comprehensive Engineering Improvement Candidate (`3.3.0-rc1`).

Strictly isolated from frozen `v3.1`, locked `v3.2`, and all 41 protected research artifacts.
"""

from graphlox.product.v33_engineering_campaign.context_quality_v33 import (
    AdaptiveContextOrganizerV33,
    AdaptiveDepthContextPackerV33,
)
from graphlox.product.v33_engineering_campaign.evaluator_v33 import (
    EvalVerdict,
    ParsedTestOutputV33,
    SWEBenchEvalResultV33,
    SWEBenchEvaluatorV33,
    parse_test_outcomes_v33,
    run_swebench_docker_eval_v33,
)
from graphlox.product.v33_engineering_campaign.patch_safety_v33 import (
    AtomicPatchSafetyPipelineV33,
    DiffValidationReportV33,
    ParsedHunkV33,
    PatchAuditRecord,
    PatchTestChangeClass,
    PatchTestWriteModeV33,
    is_explicit_test_modification_requested,
    validate_unified_diff_v33,
)
from graphlox.product.v33_engineering_campaign.planner_v33 import (
    MultiFilePlanV33,
    PlanStatus,
    StructuredMultiFilePlannerV33,
    recover_truncated_plan_json,
)
from graphlox.product.v33_engineering_campaign.reexport_resolver import (
    InferredRelationshipProvenance,
    PackageReexportRecord,
    PackageReexportResolver,
    RelationshipKind,
    is_deprecated_ast_callable,
)
from graphlox.product.v33_engineering_campaign.retrieval_v33 import (
    V33RetrievalConfig,
    V33RetrievalRefiner,
    classify_non_prod_path_v33,
    clean_and_boost_issue_query_v33,
)
from graphlox.product.v33_engineering_campaign.v33_orchestrator import (
    V33CandidateOrchestrator,
    V33OrchestratorConfig,
)

V33_VERSION = "3.3.0-rc1"

__all__ = [
    "V33_VERSION",
    "AdaptiveContextOrganizerV33",
    "AdaptiveDepthContextPackerV33",
    "AtomicPatchSafetyPipelineV33",
    "DiffValidationReportV33",
    "EvalVerdict",
    "InferredRelationshipProvenance",
    "MultiFilePlanV33",
    "PackageReexportRecord",
    "PackageReexportResolver",
    "ParsedHunkV33",
    "ParsedTestOutputV33",
    "PatchAuditRecord",
    "PatchTestChangeClass",
    "PatchTestWriteModeV33",
    "PlanStatus",
    "RelationshipKind",
    "SWEBenchEvalResultV33",
    "SWEBenchEvaluatorV33",
    "StructuredMultiFilePlannerV33",
    "V33CandidateOrchestrator",
    "V33OrchestratorConfig",
    "V33RetrievalConfig",
    "V33RetrievalRefiner",
    "classify_non_prod_path_v33",
    "clean_and_boost_issue_query_v33",
    "is_deprecated_ast_callable",
    "is_explicit_test_modification_requested",
    "parse_test_outcomes_v33",
    "recover_truncated_plan_json",
    "run_swebench_docker_eval_v33",
    "validate_unified_diff_v33",
]
