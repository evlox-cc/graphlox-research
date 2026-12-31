# GraphLox v2.5 — Parser Architecture & Tree-Sitter Evaluation

**Date**: 2026-12-27  
**Modified Modules**:
- `src/graphlox/product/parsers/python_adapter.py`
- `src/graphlox/product/parsers/polyglot_adapters.py`
- `tests/unit/product/test_v25_polyglot_deep_parsing.py`

---

## 1. Hybrid Parser Architecture Decision

| Language Group | Parser Engine (v2.5) | Rationale |
|---|---|---|
| **Python (valid syntax)** | Python 3.12 stdlib `ast` | Fastest, zero external overhead, full PEP 695 (`type X = ...`), `ast.unparse` exact signatures, decorators, dynamic `import_module`. |
| **Python (syntax errors / partial edits)** | **`tree-sitter==0.27.0` + `tree-sitter-python==0.25.0`** (with block-level recovery for unclosed delimiters) | Recovers valid sibling classes, constructors, methods, tests, and imports from half-edited Python files while still reporting the `SyntaxError` in `parse_errors`. |
| **13 Non-Python Languages** (`js`, `ts`, `tsx`, `go`, `rust`, `java`, `csharp`, `c`, `cpp`, `php`, `ruby`, `kotlin`, `swift`) | Upgraded isolated structural adapters (`polyglot_adapters.py`) | Zero additional native grammar wheels required offline (`tree-sitter-*` grammars for non-Python languages are not installed locally). Upgraded with comment/string-safe brace tracking, multi-line ES imports, class/impl scoping, test annotations, namespaces, and macros. |

---

## 2. Tree-Sitter Evaluation Summary

- **Installed locally**: `tree-sitter==0.27.0` (MIT), `tree-sitter-python==0.25.0` (MIT).
- **Verified capability**: Real CST error recovery on incomplete/broken Python files (`has_error=True`), augmented with column-0 valid-block re-parsing when an unclosed `(` suppresses Python `INDENT` tokens.
- **Not installed locally**: `tree-sitter-typescript`, `tree-sitter-go`, `tree-sitter-rust`, `tree-sitter-java`, etc. Therefore, non-Python languages are honestly classified as **Structural+** rather than full Tree-sitter ASTs.
