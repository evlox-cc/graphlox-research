# Phase 4 Statistical Analysis Readiness Report (Stage 9)

- **Verified (`src/graphlox/live_eval/analysis.py`, schema `4.5.2`)**:
  - Implements Cochran's Q omnibus test, exact two-sided McNemar test with 2-way Holm–Bonferroni adjustment (`P1`, `P2`), paired Wilcoxon signed-rank + Cliff's $\delta$ on `tier2_complete_ratio`, and deterministic 10,000-sample paired bootstrap 95% CIs (`seed=42`).
  - Intent-to-treat binary retention: all `80` tasks retained; timeouts, patch apply failures, and missing cells count as `0` and are never silently dropped; infrastructure errors reported separately.
  - Task-level pairing strictly per budget (`B=1000` and `B=4000` analyzed separately — never pooled as independent tasks).
  - Existing offline synthetic analysis unit tests in `tests/unit/live_eval/` verified passing (`100%`).
