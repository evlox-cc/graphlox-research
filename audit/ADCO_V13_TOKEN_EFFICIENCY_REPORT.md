# ADCO v1.3 — RQ-D: Cumulative Agent Token Efficiency Report

**Live Multi-Turn Agent Experiment Status**: **Not executed — pending explicit approval for live LLM execution.**

## Implemented Infrastructure (Ready for Approval)
- `src/graphlox/adco_v13/agent_accounting.py` implements:
  - `TurnUsageRecord` & `AgentTrajectoryLedger` recording provider-reported input/output/cached tokens separately from tokenizer estimates across all turns.
  - `ComparisonProtocol.EQUAL_INITIAL_BUDGET` and `ComparisonProtocol.NATURAL_EXPLORATION`.
  - Total tokens, cumulative input tokens, tokens per solved task, USD cost per solved task, tool-call counts, and turn counts.
  - Verified by unit tests (`test_agent_trajectory_ledger_and_oracle_pilot`).

## Offline Context-Token Reduction Summary (Not a Substitute for Live Cumulative Agent Tokens)
- `V0` (ADCO v1.2.1): `72,525` context tokens (`96.6%` budget utilization).
- `V7` (Combined v1.3): **`20,549` context tokens (`-71.67%`, 95% CI `[+45.7%, +68.7%]`, `41.3%` utilization)**.
- **Strict Caveat**: Offline initial-context reduction does **not** prove cumulative multi-turn agent token savings until the approved live experiment is executed.
