# GraphLox v2.5 — Honest 14-Language Capability Matrix

**Date**: 2026-12-27

| Language | Engine | Classes / Structs / Interfaces | Scoped Methods / Constructors | Imports / Re-exports | Inheritance / Implements | Tests (`NodeKind.TEST`) | Syntax-Error Recovery | Honest Support Tier |
|---|---|---|---|---|---|---|---|---|
| **Python** | `ast` + `tree-sitter-python` | Full | Full (incl. nested, `@property`) | Full (rel, abs, `__all__`, dynamic) | Full (`Protocol`, `ABC`, subclasses) | Full (`test_*` top-level & methods) | **Yes (Tree-sitter CST)** | **Full AST + Error Recovery** |
| **TypeScript / TSX** | Structural+ | Full (`class`, `interface`, `enum`, `type`, `namespace`) | Full (`constructor`, modifiers) | Multi-line ES, `require`, barrel `export *` | `extends`, `implements`, generics | `describe`/`it`/`test` | Resilient (line-based) | **Deep Structural** |
| **JavaScript** | Structural+ | Full (`class`) | Full (`constructor`, methods) | Multi-line ES, `require`, dynamic `import()` | `extends` | `describe`/`it`/`test` | Resilient | **Deep Structural** |
| **Go** | Structural+ | `struct`, `interface`, `type` aliases | Receiver methods (`func (s *T) M`) | Single & block `import (...)` + aliases | Structural (implicit) | `Test*`, `Benchmark*` | Resilient | **Deep Structural** |
| **Rust** | Structural+ | `struct`, `trait`, `enum`, `macro_rules!` | `impl` & `impl Trait for Struct` scoped methods | `use`, `pub use` re-exports | `impl Trait for Struct` | `#[test]`, `#[tokio::test]` | Resilient | **Deep Structural** |
| **Java** | Structural+ | `class`, `interface`, `enum` | Class-scoped methods | `import`, `import static` | `extends`, `implements` | `@Test` | Resilient | **Structural+** |
| **C#** | Structural+ | `class`, `interface`, `struct`, `enum` | Class-scoped methods | `using` | `:` base/interface | `[Fact]`, `[Test]`, `[Theory]` | Resilient | **Structural+** |
| **Kotlin** | Structural+ | `class`, `interface`, `object`, `enum` | Class-scoped `fun` | `import` | `:` base/interface | `@Test` | Resilient | **Structural+** |
| **Swift** | Structural+ | `class`, `struct`, `protocol`, `enum` | Class-scoped `func` | `import` | `:` base/protocol | `func test*` | Resilient | **Structural+** |
| **C** | Structural+ | `struct`, `enum`, `#define` constants | Top-level functions | `#include "..."` & `<...>` | N/A | File-path heuristic | Resilient | **Structural+** |
| **C++** | Structural+ | `class`, `struct`, `enum`, `#define` | Class-scoped methods | `#include "..."` & `<...>` | `:` public/private base | File-path heuristic | Resilient | **Structural+** |
| **PHP** | Structural+ | `class`, `interface`, `trait`, `enum` | Class-scoped `function` | `use ... as ...` | `extends`, `implements` | File-path heuristic | Resilient | **Structural+** |
| **Ruby** | Structural+ | `class`, `module` | `def`, `initialize` | `require`, `require_relative` | `< Base` | File-path heuristic | Resilient | **Structural+** |
