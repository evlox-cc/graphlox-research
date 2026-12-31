# GraphLox — Test & Validation Report (`v2.2.0-repo-intel`)

**Date**: 2026-12-27  
**Test Command**: `cd /Users/asifrec/Desktop/graphlox && .venv/bin/pytest tests/unit/ -q --tb=short`  
**Outcome**: **`207 / 207 PASSED`** (`22s`, `0` failures, `0` skipped)

---

## 1. Automated Test Coverage Breakdown

| Test Suite | Tests | Verified Scope |
|---|---:|---|
| `tests/unit/product/test_repo_intelligence.py` | 19 | All 14 priority language adapters (`python` through `swift`), malformed Python & unsupported file resilience, `.gitignore` + symlink-escape + monorepo manifest discovery, cross-file Python/TypeScript resolution (`IMPORTS`, `IMPORTS_FROM`, `INHERITS`, `OVERRIDES`, `IMPLEMENTS`, `RE_EXPORTS`, `DECLARES_ROUTE`, `TESTS`, `DEPENDS_ON`), incremental sync equivalence vs clean full rebuild + stable line-independent IDs + `widened_dependents`, CLI `graphlox repo`, all 11 MCP tools, and 8-way concurrent MCP calls. |
| `tests/unit/product/test_recall_improvements.py` | 4 | `FilteredLiteralIndex` (`cli_flag`, `config_key`, `env_var`, `route_path`, `error_message`), bare filename resolution (`sessions.py:313`), and multi-file diversity under tight budgets. |
| `tests/unit/product/test_task_aware_engine.py` | 11 | 6 realistic task understanding specs, identifier splitting, external LLM opt-in guard, refund system end-to-end retrieval, verbatim disk line & freshness verification, strict token budgeting, and **frozen research isolation + checksum regression**. |
| Existing Unit & Phase 4 Hardening Suites (`tests/unit/...`) | 173 | ADCO v1.1, ADCO v1.2.1 acceleration equivalence, live eval orchestrator, `SpendingGuard`, `OpenRouterProvider`, `patch_validator`, Docker preflight, `ResumePolicy`. |
| **Total** | **207** | **`207 / 207 PASSED (100%)`** |

---

## 2. Retrieval Evaluation Summary (Preserved From Offline Ablation)

Measured offline on 15 real SWE-bench snapshots (`audit/task_aware_recall_ablation_results.json`, 4,000-token budget, zero LLM calls):
- **`DEV_5`**: Gold File Recall **`76.7%`** (`combined_v2_1`, up from `50.0%` baseline), **`100.0%`** exact verbatim disk-line & provenance accuracy.
- **`DIAGNOSTIC_B_5`**: Gold File Recall **`40.0%`** (up from `30.0%`), Symbol-in-Ctx Recall **`65.0%`** (up from `33.3%`), **`100.0%`** exact verbatim disk-line & provenance accuracy.
- **`UNTOUCHED_C_5`** (5 never-inspected Stage 2 tasks): Gold File Recall **`43.3%`**, **`100.0%`** exact verbatim disk-line & provenance accuracy.

---

## 3. Frozen Research Regression Confirmation

- `test_frozen_research_isolation_and_checksums`: **PASSED** (`0` imports of `graphlox.product` in frozen namespaces; `11 / 11` protected checksums exact match).
