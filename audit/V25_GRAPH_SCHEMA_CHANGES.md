# GraphLox v2.5 — Graph Schema Changes Report

**Date**: 2026-12-27

## Schema Compatibility Verdict: **100% Backward Compatible (`schema_version = "2.0.0"`)**

No unnecessary new `NodeKind` or `EdgeKind` enum values were introduced. All v2.5 deep parsing improvements map cleanly onto the existing canonical schema:
- TypeScript `namespace` → `NodeKind.MODULE`
- Jest/Vitest `describe`/`it`/`test`, Python `unittest` methods, Rust `#[test]`, Go `Benchmark*`, Java/Kotlin `@Test`, C# `[Fact]`/`[Test]`, Swift `func test*` → `NodeKind.TEST`
- Go `type Alias = T` → `NodeKind.TYPE_ALIAS`
- C/C++ `#define CONST` → `NodeKind.CONSTANT`
- Rust `impl` methods and Java/C#/Kotlin/Swift/PHP/C++ class methods → `NodeKind.METHOD` with accurate `parent_id` and `CONTAINS` edge from the enclosing class/struct.

Existing `.graphlox/repo_graph.sqlite` and `.graphlox/repo_graph.json` schema `2.0.0` consumers remain 100% compatible.
