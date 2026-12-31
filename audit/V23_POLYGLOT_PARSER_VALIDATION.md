# GraphLox v2.3 — Phase 2 Polyglot Parser Validation

**Date**: 2026-12-27  
**Validated Languages**: All 14 priority languages (`test_all_14_language_adapters_extract_declarations_and_spans`, `test_malformed_python_and_unsupported_files_handled_safely`).

| Language | Parser Backend | Classes/Structs/Interfaces | Functions/Methods/Ctors | Imports/Exports | Inheritance/Implements | Calls | Syntax Error Safety | Support Level |
|---|---|---|---|---|---|---|---|---|
| **Python** | Stdlib `ast` | Full (incl. Protocol/ABC/Enum/nested) | Full (incl. async, nested, `@property`) | Full (direct/rel/alias/`*`/dynamic/`__all__`) | Full | Full | Caught (`parse_errors`) | **Full AST** |
| **JS / TS / TSX** | Structural adapter | Classes, interfaces, enums, type aliases | Functions, arrow fns, methods, ctors | Named, default, `* as`, `require`, dynamic, barrel re-exports | `extends`, `implements` | Brace-span calls + `new` | Resilient | **Structural (partial on multi-line generics)** |
| **Go** | Structural adapter | `struct`, `interface` | `func`, receiver methods, `Test*` | Single & block `import` | — | Brace-span calls | Resilient | **Structural** |
| **Rust** | Structural adapter | `struct`, `trait`, `enum` | `fn` | `use` (crate/super/self/`*`) | `impl Trait for Type` | Brace-span calls | Resilient | **Structural** |
| **Java / C# / C / C++ / PHP / Kotlin / Swift** | `CStyleOOPAdapter` | Classes, interfaces, protocols, structs, enums, traits | Typed functions/methods (`fun`/`func`/`function`) | `import`/`using`/`#include`/`use` | `:`, `extends`, `implements` | Brace-span calls | Resilient | **Structural (basic on C++ templates/macros)** |
| **Ruby** | `RubyAdapter` | `class`, `module` | `def`, `initialize` | `require`, `require_relative` | `<` | Block calls | Resilient | **Structural** |

**Honest Assessment**: Python has full AST-grade fidelity; the 13 non-Python languages have verified structural extraction (passing all 14 automated fixture tests and exact 1-based line-range assertions) with known structural-parser limits on complex multi-line syntax until optional Tree-sitter grammars are added.
