# Phase 4 Decision Log

## DEC-001
- **Timestamp:** `2026-12-21T20:10:00+0530`
- **Stage:** Stage 04 (Approval Gate A)
- **Question:** Remediate `IndentationError` on line 1 of `src/graphlox/graph/oop_resolver.py` and missing Docker `PATH` in `~/.zshrc`.
- **Evidence:** `git diff` showed accidental leading spaces on line 1 only; `~/.zshrc` lacked `/Applications/Docker.app/Contents/Resources/bin`.
- **Options:** (1) Apply 1-line whitespace fix and guarded `~/.zshrc` PATH; (2) Leave blocked.
- **Decision:** Applied both fixes after receiving explicit user `approve` at `2026-12-21T20:09:57+0530`. Verified clean `git diff`, `.venv/bin/graphlox --help` exit `0`, `140/140` pytest pass, and `docker --version` / `docker info` in new interactive `zsh` shell.
- **Rationale:** Restores working CLI and Docker access without altering any algorithm or protocol behavior.
- **Approval Requirement:** Explicit user approval (Gate A).
- **Approval Evidence:** User message `"approve"` (`2026-12-21T20:09:57+0530`).
- **Protocol Impact:** `NONE`

## DEC-002
- **Timestamp:** `2026-12-21T20:18:00+0530`
- **Stage:** Stage 09 (Approval Gate C)
- **Question:** Whether to provision `80` held-out snapshots + official SWE-bench Docker images, add `"keep_alive": 0` to `OllamaLocalProvider.generate()`, and launch Stage 10 (`640` runs).
- **Evidence:** `graphlox eval preflight` reported `ready_for_live_execution: false` (`80/80` snapshots missing); Stage 05 showed `~1.16 GiB` swapouts when Ollama stayed resident alongside Docker and noted `OllamaLocalProvider` omits `"keep_alive": 0`.
- **Options:** (1) Provision snapshots/images + approve `"keep_alive": 0` + launch Stage 10; (2) Provision only and re-verify preflight before Stage 10; (3) Halt.
- **Decision:** Stop at Stage 09 Gate C and present all findings and blockers to the user.
- **Rationale:** Master Execution Controller Gate C prohibits launching Stage 10 or downloading SWE-bench datasets/images without explicit user approval.
- **Approval Requirement:** Explicit user approval (Gate A for `keep_alive: 0`, Gate C for provisioning & Stage 10).
- **Approval Evidence:** Pending.
- **Protocol Impact:** `NONE`
