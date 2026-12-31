# GraphLox v2.6 — CLI & Installation Validation Report

**Date**: 2026-12-27

---

## 1. CLI Command Validation (`graphlox repo ...`)

All 8 product CLI commands are verified in `tests/unit/product/test_v26_agent_interoperability.py` and `test_repo_intelligence.py`:
- `graphlox repo init --root <dir>` → exit `0`
- `graphlox repo index --root <dir>` → exit `0`
- `graphlox repo sync --root <dir>` → exit `0`
- `graphlox repo status --root <dir>` → exit `0`
- `graphlox repo query <q> --root <dir>` → exit `0`
- `graphlox repo affected <node> --root <dir>` → exit `0`
- `graphlox repo context <task> --root <dir> --budget <N>` → exit `0`
- `graphlox repo mcp --root <dir>` → verified via live stdio JSON-RPC 2.0 subprocess

---

## 2. Packaging & `npx` Evaluation

- **Current Packaging (`pyproject.toml`)**: Standard PEP 621 Python 3.12+ package (`setuptools`) exposing `[project.scripts] graphlox = "graphlox.cli:main"` with compiled dependencies (`tree-sitter`, `tree-sitter-python`, `tiktoken`).
- **Evaluation of `npx graphlox ...`**: **NOT RECOMMENDED** at this stage. `npx` is not installed on this host, and shipping a second Node.js shim package would add cross-runtime maintenance and native-wheel bootstrapping fragility.
- **Recommended Zero-Friction Distribution**: `uvx graphlox repo ...` (`uvx` is already available at `/Users/asifrec/.local/bin/uvx`) or `pip install -e .` / `pipx install graphlox`.
