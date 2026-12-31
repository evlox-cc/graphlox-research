# ADCO v1.3 — Test Execution Report

**Date**: 2026-12-25  
**Command**: `.venv/bin/pytest tests/unit/ -q --tb=short`

## Executed Test Suites
- `tests/unit/adco_v13/test_adco_v13.py`: **12 / 12 PASSED**
  - Edge rendering: all-edge preservation in `COMPACT_QNAME` & `GROUPED_ADJACENCY`, token reduction vs verbose, exact Top-K omission accounting.
  - Test selection: `TASK_INTENT_FILTER` excludes unrelated tests on `BUG_FIX` while retaining tests on `TaskKind.TEST` / explicit test prompts.
  - Early stopping & `V0`–`V7`: `V0` matches frozen `ADCOv121Assembler` byte-for-byte; all 8 variants (`V0`–`V7`) respect strict budget bounds and determinism.
  - Agent accounting & oracle pilot: cumulative multi-turn token/cached-token ledger, cost calculation, and pilot readiness gate verified.
- `tests/unit/adco_v121/`: **34 / 34 PASSED** (zero regressions).
- Full `tests/unit/` suite: **159 / 159 PASSED** (0 failures).
