"""Isolated GraphLox Source-Debugged Candidate (`v29-source-debug-candidate-01`).

Strictly isolated from ADCO v1.1/v1.2.1, Spec 37, v2.6, v2.7, frozen `v28-research-candidate-01`,
and frozen `v28-coding-reliability-candidate-01`.

Confirmed source-level fixes:
- SD-01 (Context Diversity + AST Drill-Down Balance): Keeps AST class/file drill-down (`RC-CODE-02A`)
  and strict non-prod triggers (`RC-CODE-01A`) while restoring multi-file `per_file_cap` (`0.56` @ 2K,
  `0.36` @ 4K) so file recall never regresses at 4K while gold-symbol line coverage improves.
- SD-02 (Hardened Patch Extraction, Validation & Compilation): Accepts unambiguous delimiter variants
  (`<<<END`/`>>>END`, `===`/`=======`, optional `<<<REPLACE`), detects degenerate repetition loops &
  truncated responses, enforces strict atomic multi-edit rollback (zero silent partial or ambiguous applies),
  and preserves strict path confinement & deterministic uniform-indent matching.
- SD-03 (True Delta SQLite Graph + Lexical Persistence): `DeltaRepoGraphStore.save_delta()` updates
  only changed nodes/edges/files in one atomic WAL transaction alongside `IncrementalLexicalStore`,
  with automatic corrupt-DB fallback and 100% equivalence to clean full rebuild.
"""

from graphlox.product.v29_debug.context_builder import BalancedCodingContextPacker
from graphlox.product.v29_debug.delta_graph_store import DeltaRepoGraphStore
from graphlox.product.v29_debug.engine import (
    V29_DEBUG_VERSION,
    V29DebugConfig,
    V29DebugEngine,
)
from graphlox.product.v29_debug.patch_pipeline import (
    EditDiagnostic,
    PatchValidationResultV29,
    SearchReplaceCompileResultV29,
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
    extract_unified_diff_v29,
    validate_unified_diff_v29,
)

__all__ = [
    "V29_DEBUG_VERSION",
    "BalancedCodingContextPacker",
    "DeltaRepoGraphStore",
    "EditDiagnostic",
    "PatchValidationResultV29",
    "SearchReplaceCompileResultV29",
    "V29DebugConfig",
    "V29DebugEngine",
    "compile_search_replace_to_diff_v29",
    "detect_repetition_or_truncation",
    "extract_search_replace_blocks_v29",
    "extract_unified_diff_v29",
    "validate_unified_diff_v29",
]
