# Phase 4 Result Store & Resume Reliability Report (Stage 6)

- **Verified Existing Guarantees (`src/graphlox/live_eval/store.py`)**:
  - Atomic writes (`tempfile.mkstemp` + `fsync` + `os.replace`), thread-safe locking, credential redaction, append-only `records.jsonl`, unique `attempt_id` enforcement (rejects duplicates), separate per-attempt raw artifacts.
- **Resume Semantics Hardening Added**:
  - Added `ResumePolicy` enum (`SKIP_COMPLETED_ONLY` [frozen default], `SKIP_ALL_ATTEMPTED` [prevents silent retry of `TIMED_OUT`/`FAILED`], `SKIP_TERMINAL_NON_INFRA` [allows retries only for `INFRASTRUCTURE_ERROR`]) plus `resumable_skip_keys()` and `latest_status_by_key()`.
- **Offline Tests**: Verified fresh run, completed run, timed-out run, infra error, duplicate `attempt_id` rejection, explicit retry attempt numbering, and all 3 resume policies.
