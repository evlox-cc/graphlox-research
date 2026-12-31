# GraphLox v2.3 — Phase 3 Cross-File Graph Correctness Validation

**Date**: 2026-12-27  
**Tests**: `test_cross_file_resolution_imports_calls_overrides_routes_and_tsconfig`, `test_cross_file_circular_imports_and_ambiguous_calls_never_fabricated`.

## Verified Relationship Types & Evidence Provenance
- **Verified Present & Referentially Valid (`0` dangling edges)**: `CONTAINS`, `DEFINES`, `IMPORTS`, `IMPORTS_FROM`, `RE_EXPORTS`, `CALLS`, `INSTANTIATES`, `INHERITS`, `IMPLEMENTS`, `OVERRIDES`, `TESTS`, `DECLARES_ROUTE`, `DEPENDS_ON` (external `requests` minted as `EXTERNAL_DEPENDENCY`).
- **Circular Imports**: `a.py <-> b.py` both resolved cleanly as `EdgeKind.IMPORTS` (`EvidenceType.RESOLVED`) with zero infinite loops.
- **Ambiguity Preservation**: When `m1.dup_op` and `m2.dup_op` existed without explicit import in `caller.py`, `CrossFileResolver` refused to guess (`0` false-positive `CALLS` edges; recorded `ambiguous_calls_skipped >= 1`).
- **Controlled Fixture Precision / Recall**:
  - Imports & Re-exports (Python relative/absolute + TS `tsconfig.json` `@pay/*` + barrel `export *`): **Precision `100%` (0 FP)**, **Recall `100%` (0 FN)** on verified fixtures.
  - Inheritance / Implements / Overrides: **Precision `100%` (0 FP)**, **Recall `100%` (0 FN)** on verified fixtures.
  - Scoped Call Graph: **High Precision (0 fabricated ambiguous edges)**; recall intentionally bounded on dynamic/untyped attribute dispatch (`self.attr.method()`).
