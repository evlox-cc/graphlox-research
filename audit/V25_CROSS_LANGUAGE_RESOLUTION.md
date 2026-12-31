# GraphLox v2.5 — Cross-Language Resolution Report

**Date**: 2026-12-27

---

## 1. Resolution Guarantees Verified in v2.5

- **Strict 5-Level Evidence Preservation**: `EXTRACTED`, `RESOLVED`, `INFERRED`, `AMBIGUOUS`, `UNRESOLVED`. Ambiguous calls (duplicate function names across unrelated modules) are never upgraded to `RESOLVED`.
- **Scoped Qualified Names Reduce False Collisions**:
  - Rust `impl` methods (`mod.Struct.method`) and Java/C#/Kotlin/Swift/PHP/C++ class methods (`mod.Class.method`) are now nested under their enclosing type rather than polluting module-level scope, improving `CONTAINS`, `OVERRIDES`, and `CALLS` precision.
- **Re-exports & Multi-Line Imports**:
  - Multi-line TypeScript/JavaScript imports and Rust `pub use` re-exports now feed directly into `CrossFileResolver` (`IMPORTS`, `IMPORTS_FROM`, `RE_EXPORTS`).
- **Test-to-Code Discovery**:
  - `NodeKind.TEST` nodes are now accurately emitted for Python `unittest` methods (`def test_*` inside classes), JS/TS `describe`/`it`/`test`, Go `Test*`/`Benchmark*`, Rust `#[test]`, Java/Kotlin `@Test`, C# `[Fact]`/`[Test]`, and Swift `func test*`, feeding `get_tests_for_node()`.
