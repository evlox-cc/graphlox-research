# Stage 03 — Docker & SWE-bench Provisioning Readiness

> **Timestamp:** `2026-12-21T20:08:08+0530`  
> **Stage:** 03 — Docker and SWE-bench Readiness  
> **Status / Verdict:** **`PASS (With PATH Remediation Pending)`**

## 1. Docker Engine & VM Verification

Verified via `PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker ...` (exit code `0`):

| Field | Verified Value |
|---|---|
| **Client / Server Version** | `29.10.2` (build `57d3ebd`) |
| **Architecture / OS** | `x86_64` / `linux` (native `linux/amd64`, zero emulation) |
| **Context** | `docker-desktop` |
| **VM CPUs** | `16` |
| **VM Memory** | `8,320,884,736` bytes (`~7.75 GiB`) |
| **Images** | `1` (`hello-world:latest`, `8c1bdbe92e92`, `25.9 kB`) |
| **Containers / Volumes / Build Cache** | `0` / `0` / `0 B` |
| **Host Disk Free** | `390 GiB` of `466 GiB` |
| **`hello-world` Verification** | Passed previously (`2026-12-21T19:36+0530`, digest `sha256:8c1bdbe92e92...`) |

## 2. Shell PATH Audit & Proposed Fix

- **Login shells (`~/.zprofile`):** Docker Desktop already added `export PATH="$PATH:/Users/asifrec/.docker/bin"` (which symlinks `docker` and `docker-credential-desktop`).
- **Non-login interactive shells (`~/.zshrc`):** Missing Docker `bin` directory, causing `docker` and `docker-credential-desktop` not found in non-login shells.
- **Proposed non-duplicating `~/.zshrc` addition:**
  ```zsh
  case ":$PATH:" in
    *":/Applications/Docker.app/Contents/Resources/bin:"*) ;;
    *) export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin" ;;
  esac
  ```

## 3. SWE-bench Image & Storage Plan

- **Current Status:** Zero SWE-bench images pulled (per Stage 03 restrictions).
- **Storage Plan:** `390 GiB` free provides ample headroom for official `linux/amd64` SWE-bench images (estimated `50–150 GiB` across 80 tasks with periodic image pruning if needed).
- **Resource Plan:** Run Ollama inference and SWE-bench Docker validation sequentially so Docker VM (`~7.75 GiB` cap) and Ollama (`~5.5 GB`) do not compete during heavy test runs.
