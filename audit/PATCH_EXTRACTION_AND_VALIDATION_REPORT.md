# Patch Extraction & Validation Report (Stages 3–4)

- **Frozen Compatibility**: `extract_unified_diff()` in `src/graphlox/live_eval/agent.py` remains untouched as the default for frozen Phase 4 runs.
- **New Strict Validator**: `src/graphlox/live_eval/patch_validator.py` implements:
  - `validate_unified_diff()` classifying `VALID`, `EMPTY`, `MALFORMED_HEADERS`, `TRUNCATED`, `PATH_TRAVERSAL`, `INVALID_PATH`, `DUPLICATE_FILE_OP`, and `INVALID_HUNK` — **zero silent repair**.
  - `apply_patch_in_isolated_worktree()` executing `git apply --check` + `git apply` strictly inside a disposable detached `git worktree` with guaranteed `finally` cleanup and full command/exit/stdout/stderr/timestamp audit capture.
- **Offline Tests**: All validation and isolated-worktree application cases (modify, new, delete, empty, malformed, truncated, path traversal, absolute path, duplicate file op, missing target, timeout) verified passing in `tests/unit/live_eval/test_phase4_readiness_hardening.py`.
