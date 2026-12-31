# Phase 4 Blockers

## BLK-001 — `RESOLVED`
- **Date:** `2026-12-21T20:08:08+0530` | **Resolved:** `2026-12-21T20:11:38+0530`
- **Severity:** `HIGH` | **Stage:** Stage 04
- **Exact Error / Evidence:** `IndentationError: unexpected indent` at `src/graphlox/graph/oop_resolver.py:1`.
- **Resolution Evidence:** User approved Gate A (`20:09:57+0530`); removed accidental leading spaces on line 1; `git diff` empty; `.venv/bin/graphlox --help` exits `0`; `140/140` pytest tests pass.

## BLK-002 — `RESOLVED`
- **Date:** `2026-12-21T20:08:08+0530` | **Resolved:** `2026-12-21T20:10:15+0530`
- **Severity:** `MEDIUM` | **Stage:** Stage 03
- **Exact Error / Evidence:** `/Applications/Docker.app/Contents/Resources/bin` missing from `~/.zshrc`.
- **Resolution Evidence:** User approved (`20:09:57+0530`); added guarded non-duplicating PATH entry to `~/.zshrc`; verified `docker --version` (`29.10.2`) and `docker info` (`x86_64`) in fresh `zsh -ic` shell.

## BLK-003 — `OPEN`
- **Date:** `2026-12-21T20:11:00+0530`
- **Severity:** `HIGH` | **Stage:** Stage 09 (Pre-Stage 10)
- **Exact Error / Evidence:** `graphlox eval preflight` reports `snapshots: 80/80 local checkouts missing` (`ready_for_live_execution: false`).
- **Validity Impact:** Stage 10 cannot extract repository context without verified local checkouts at exact `base_commit` SHA-1s.
- **Safe Options:** Clone the 12 frozen repositories and check out all 80 exact `base_commit` snapshots, then run `graphlox eval verify-snapshots`.
- **Required Approval:** Explicit user approval to download SWE-bench repository snapshots.
- **Status:** `OPEN`

## BLK-004 — `OPEN`
- **Date:** `2026-12-21T20:11:00+0530`
- **Severity:** `HIGH` | **Stage:** Stage 09 (Pre-Stage 10)
- **Exact Error / Evidence:** `0 / 80` official SWE-bench Docker images (`swebench/sweb.eval.x86_64.<id>:latest`) are pulled locally.
- **Validity Impact:** Official SWE-bench `FAIL_TO_PASS` / `PASS_TO_PASS` Docker validation requires these images.
- **Safe Options:** Pull official SWE-bench images (`390 GiB` free disk available) with periodic cleanup if needed.
- **Required Approval:** Explicit user approval to pull SWE-bench Docker images.
- **Status:** `OPEN`

## BLK-005 — `OPEN`
- **Date:** `2026-12-21T20:16:05+0530`
- **Severity:** `MEDIUM` | **Stage:** Stage 05 / Stage 09
- **Exact Error / Evidence:** `OllamaLocalProvider.generate()` (`src/graphlox/live_eval/providers.py`) does not set `"keep_alive": 0`, leaving the model + KV cache resident in `5.5 GB` RAM for 4–5 min (caused `+1.16 GiB` swapouts alongside Docker in Stage 05 and risks warm KV cache reuse).
- **Validity Impact:** Protocol (`research/37` §4.1) requires cold KV cache between independent single-turn tasks; unloading after each call also prevents RAM contention with Docker.
- **Safe Options:** Add `"keep_alive": 0` to `OllamaLocalProvider.generate()` payload (1-line edit under Gate A).
- **Required Approval:** Approval Gate A (explicit user approval for source edit).
- **Status:** `OPEN`
