"""Isolated GraphLox Coding-Reliability Candidate (`v28-coding-reliability-candidate-01`).

Strictly isolated from frozen ADCO v1.1/v1.2.1, Spec 37, v2.6, v2.7, and frozen
`v28-research-candidate-01`. Addresses confirmed forensic root causes:
- RC-CODE-01A: Strict non-production path trigger (fixes `"example"` prose bug).
- RC-CODE-02A: Class/File AST drill-down + complete-function-first context packing.
- RC-CODE-05 / RC-CODE-07: Strict deterministic diff validation, 1-shot auditable repair,
  and verbatim SEARCH/REPLACE -> unified-diff compiler.
- RC-11: Per-file incremental SQLite lexical synchronization with clean-rebuild equivalence.
"""

from graphlox.product.v28_coding_reliability.context_builder import CodingContextPacker
from graphlox.product.v28_coding_reliability.engine import (
    CODING_RELIABILITY_VERSION,
    CodingReliabilityConfig,
    CodingReliabilityEngine,
)
from graphlox.product.v28_coding_reliability.incremental_lexical import IncrementalLexicalStore
from graphlox.product.v28_coding_reliability.patch_pipeline import (
    PatchValidationResult,
    SearchReplaceCompileResult,
    compile_search_replace_to_diff,
    extract_search_replace_blocks,
    validate_unified_diff_strict,
)

__all__ = [
    "CODING_RELIABILITY_VERSION",
    "CodingContextPacker",
    "CodingReliabilityConfig",
    "CodingReliabilityEngine",
    "IncrementalLexicalStore",
    "PatchValidationResult",
    "SearchReplaceCompileResult",
    "compile_search_replace_to_diff",
    "extract_search_replace_blocks",
    "validate_unified_diff_strict",
]
