# GraphLox v2.6 — Integration Tests Report (8 Agent Workflows)

**Date**: 2026-12-27  
**Test Suite**: `tests/unit/product/test_v26_agent_interoperability.py`

## Deterministic Workflow Results (Zero Live LLM Calls)

| # | Agent Workflow | MCP Tools Exercised | Verified Outcome |
|---|---|---|---|
| 1 | Find where a feature is implemented | `graphlox_query` | Located `issue_refund` in `app/service.py` |
| 2 | Trace a function across multiple modules | `graphlox_callees`, `graphlox_path` | Traced `post_refund_endpoint -> issue_refund -> record_refund` |
| 3 | Identify files affected by an API change | `graphlox_affected` | Surfaced `app/service.py` and `app/api.py` transitively |
| 4 | Find tests related to a function | `graphlox_tests` | Located `tests/test_refund.py` |
| 5 | Understand a configuration setting | `graphlox_query` | Located `MAX_REFUND_DAYS` in `app/config.py` |
| 6 | Trace an error from its origin to its callers | `graphlox_callers` | Linked `RefundPolicyError` to `record_refund` |
| 7 | Locate dependencies before editing a module | `graphlox_get_neighbors` (`policy="refactor"`) | Returned bounded incoming/outgoing neighbors |
| 8 | Build multi-file context & verify Context Contract | `graphlox_context`, `graphlox_sync` | Verified `contract_version="2.6.0"`, `tokens_used <= 2000`, `freshness.all_fresh=True`, `relationships`, `uncertainties`, and live stdio subprocess MCP transport |
