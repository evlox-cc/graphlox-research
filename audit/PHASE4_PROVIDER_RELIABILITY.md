# Phase 4 Provider Reliability Audit (Stage 7)

- **Verified (`src/graphlox/live_eval/providers.py`)**:
  - Strictly reads API keys from environment variables; `CredentialRedactor` scrubs `sk-ant-*`, `sk-*`, `AIza*`, `Authorization: Bearer`, `x-api-key`, and active secrets from all logs and artifacts.
  - Typed error hierarchy (`AuthenticationError`, `RateLimitError` with `retry_after_seconds`, `ProviderTimeoutError`, `ProviderUnavailableError`) with explicit `retryable` flags.
  - Missing token/cache/cost fields remain `None` (never replaced with `0` or estimates); local Ollama explicitly marked `local_zero_billing`.
  - No live provider calls executed during this audit.
