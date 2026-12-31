# GraphLox v2.5 — Deep Parsing Validation Report

**Date**: 2026-12-27  
**Validation Suite**: `tests/unit/product/test_v25_polyglot_deep_parsing.py`

---

## 1. Verified v2.5 Parsing Improvements

1. **Tree-sitter Python Syntax-Error Recovery**:
   - Fixture `app/broken.py` with unclosed `def broken_func(x:` followed by `class ValidService` (`__init__`, `handle`) and `def test_valid_behavior()`:
   - **v2.3**: Returned `0` declarations and `0` imports.
   - **v2.5**: Recovers `100%` of valid sibling declarations (`ValidService`, `__init__`, `handle`, `test_valid_behavior`) and `100%` of imports (`os`, `pkg.utils`), while still recording `SyntaxError line 4: '(' was never closed` in `parse_errors`.
2. **Comment & String-Safe Brace Span Tracking (`_find_brace_block_end`)**:
   - Fixture `src/billing.ts` with `const s = '} not a real closing brace {'; // }` inside `formatBrace()`:
   - **v2.3**: Prematurely closed `formatBrace` at line 11.
   - **v2.5**: Accurately computes `end_line = 13`.
3. **Multi-Line ES Imports, TS Namespaces, Jest/Vitest Tests**:
   - Verified `import {\n  alpha,\n  beta as b\n} from './core'`, `export namespace Billing`, and `describe('billing flow', ...)` (`NodeKind.TEST`).
4. **Rust `impl` Method Scoping, `#[test]`, `macro_rules!`, `pub use`**:
   - `run` inside `impl Executable for Worker` is now scoped as `NodeKind.METHOD` with `parent_qualified_name = "src.worker.Worker"` (previously top-level `FUNCTION`), `#[test]` emits `NodeKind.TEST`, `macro_rules!` emits a callable declaration, and `pub use` emits an `ExtractedExport`.
5. **Class-Scoped Methods & Test Annotations across Java, C#, Kotlin, Swift, C/C++**:
   - Verified `java.OrderTest.OrderTest.verifyOrder` (`test`), `cs.OrderTests.OrderTests.CheckTotal` (`test`), `swift.AuthTests.AuthTests.testLogin` (`test`), and C `#define MAX_RETRIES` (`constant`).
6. **14-Language Multi-Repo Fixture**:
   - `14 / 14` languages discovered, parsed, resolved, and indexed with **`0` referential integrity errors** and **`100%` exact 1-based line spans**.
