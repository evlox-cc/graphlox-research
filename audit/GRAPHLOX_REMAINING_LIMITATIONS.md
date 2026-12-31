# GraphLox — Remaining Limitations & Honest Boundaries (`v2.2.0-repo-intel`)

**Date**: 2026-12-27

---

## 1. Clearly Identified Limitations

1. **Non-Python Parsing Uses Lightweight Structural Adapters (Not Full Tree-Sitter Concrete Syntax Trees)**:
   - Python uses stdlib `ast` for full AST accuracy.
   - The 13 non-Python languages (`javascript`, `typescript`, `tsx`, `go`, `rust`, `java`, `csharp`, `c`, `cpp`, `php`, `ruby`, `kotlin`, `swift`) use isolated, deterministic brace/line structural adapters so GraphLox runs out-of-the-box with **zero native wheel build failures**.
   - Complex multi-line generics, nested lambdas, preprocessor macros (C/C++), or destructured imports in non-Python languages may not be fully captured until optional `tree-sitter-*` grammar backends are plugged into the existing `LanguageAdapter` interface.
2. **Type-Directed Dynamic Dispatch & Dependency Injection**:
   - Static inheritance (`INHERITS`), interface implementation (`IMPLEMENTS`), and method overrides (`OVERRIDES`) are resolved across files, and ambiguous calls are conservatively skipped (`ambiguous_calls_skipped` in `build_metadata`) rather than guessed.
   - Full inter-procedural type inference (e.g., resolving `self.service.run()` through untyped Python attributes or runtime DI containers) is not yet implemented.
3. **File-System `watch` Daemon**:
   - `graphlox repo sync` provides fast, lock-safe incremental updates (`38.5 ms` on `requests`, `989.5 ms` on `pylint`), and can be triggered by editor hooks or `git` hooks; a long-running OS `fsevents`/`inotify` background watcher daemon was not added to keep dependencies minimal.
4. **Precision vs. Recall Tradeoff on Multi-File Diversity**:
   - As measured in `audit/TASK_AWARE_RECALL_IMPROVEMENT_REPORT.md`, enabling two-pass diversity boosted `DEV_5` recall to `76.7%` while reducing precision on single-file tasks; indexing function-body string literals/docstrings and caching the BM25 inverted index across queries remain valuable next optimizations.
5. **NPM Wrapper (`npx graphlox`)**:
   - The Python CLI (`graphlox repo ...`) and stdio MCP server (`graphlox repo mcp`) are fully implemented and tested; a thin Node/npm wrapper package publishing `npx graphlox` is outside this Python-repo scope and remains a packaging step if desired later.
