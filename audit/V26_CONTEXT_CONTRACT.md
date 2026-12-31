# GraphLox v2.6 — Model-Agnostic Context Contract (`v2.6.0`)

**Date**: 2026-12-27  
**Contract Version**: `CONTEXT_CONTRACT_VERSION = "2.6.0"` (`RepoIntelligenceEngine.context()` / `graphlox_context`)

---

## 1. Contract Schema

Every `graphlox_context` response returns a deterministic, LLM-independent JSON object containing:

| Field | Type | Guarantee |
|---|---|---|
| `contract_version` | `string` (`"2.6.0"`) | Versioned contract identifier for downstream agents |
| `version` | `string` (`"2.6.0-repo-intel"`) | Engine implementation version |
| `task_spec` | `object` | Structured task interpretation (`intent`, `explicit_terms`, `inferred_concepts`, `search_terms`, `uncertainties`) |
| `traversal_policy` | `string` | Selected policy (`feature` \| `bug_fix` \| `refactor`) |
| `token_budget` / `tokens_used` / `remaining_budget` | `int` | Exact `TiktokenTokenizer` accounting; `tokens_used <= token_budget` strictly enforced |
| `selected_files` | `list[str]` | Sorted repository-relative paths of included files |
| `selected_snippets` | `list[object]` | Exact disk-verified symbols (`node_id`, `qualified_name`, `kind`, `language`, `file_path`, `start_line`, `end_line`, `context_start_line`, `context_end_line`, `file_sha256`, `is_fresh`, `reason`, `score`) |
| `relationships` | `list[object]` | Directed edges connecting selected nodes with `kind`, `evidence_type`, `confidence`, `source_file`, `line_no` |
| `omitted` | `list[object]` | Explicit omission reasons (`budget_exceeded`, `duplicate_span_covered`, `stale_or_unavailable`) |
| `uncertainties` | `object` | `task_uncertainties`, `ambiguous_relationships` (`AMBIGUOUS`/`UNRESOLVED`), `stale_omitted_count` |
| `freshness` | `object` | `all_fresh`, `stale_omitted_count`, `indexed_at_utc` |
| `rendered_context` | `string` | Secret-redacted, line-numbered, disk-verified verbatim source blocks |
| `elapsed_ms` | `float` | Wall-clock assembly latency |

Zero model-specific prompt formatting or provider coupling exists anywhere in the contract.
