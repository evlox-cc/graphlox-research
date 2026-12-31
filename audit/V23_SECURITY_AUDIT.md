# GraphLox v2.3 — Phase 10 Security Audit

**Date**: 2026-12-27  
**Automated Security Suite**: `test_security_no_code_execution_secret_redaction_and_mcp_bounds`, `test_repo_discovery_gitignore_symlink_escape_and_manifests`.

| Threat Vector | Pre-Audit Behavior | Remediation Applied | Post-Audit Verification |
|---|---|---|---|
| Arbitrary code execution during indexing | Safe (static `ast.parse` / regex only) | None needed | **PASS** — Malicious module-level file-write payload never executed. |
| Symlink escaping repository root | Safe (`relative_to` check in `RepoDiscovery`) | Preserved | **PASS** — `escape_link.py -> ../outside_secret.py` rejected. |
| Path traversal via tampered graph JSON | **VULNERABLE (DEF-04)** | Added `disk_path.relative_to(self._root)` in `repo_intel.py` & `context_builder.py` | **PASS** — `../../etc/passwd` rejected (`None`). |
| Sensitive credential files (`.env`, `.pem`, `.key`) | Partially skipped (no `.env` extension match, but `.pem`/`.key`/`.env.*` not explicitly listed) | Added `security.py::is_sensitive_file()` in `RepoDiscovery` | **PASS** — `.env`, `cert.pem` excluded. |
| Embedded API keys in indexed source files | **VULNERABLE (DEF-01)** — raw `sk-ant-...` leaked in context | Added `security.py::redact_secrets()` applied to retrieved snippets | **PASS** — `sk-ant-api03...` scrubbed to `[REDACTED_SECRET]`. |
| MCP argument abuse / DoS (`top_k=-5`, `max_depth=999`) | **VULNERABLE (DEF-02)** | Added strict `_req_str` / `_bounded_int` validation in `ProductMCPServer` | **PASS** — All out-of-range args rejected cleanly. |
| Binary / oversized / malformed files | Safe (NUL-byte guard, 1 MB cap, `SyntaxError` catch) | Preserved | **PASS** — Binary and broken syntax files handled without crash. |
| Corrupted index JSON | **CRASHED in `status()` (DEF-03)** | Caught decode errors cleanly in `status()` | **PASS** — Structured `corrupted: True` + `sync()` auto-recovery. |
