# Phase 4 Resource & Cost Estimate (Stage 10 — Estimates Only)

*Pricing assumptions are documented estimates (no live provider pricing calls executed).*

| Component | Basis | Estimated Quantity |
|---|---|---|
| **10-Task Qualification Pilot** | `4 arms × 2 budgets × 10 tasks = 80` runs | `~240K` in tok, `~65K` out tok (`~$1.50–$2.00` Sonnet 4 / `~$1.00` GPT-4.1) |
| **Full 640-Run Core Matrix** | `320` runs @ `~1,400` in + `320` runs @ `~4,600` in + `~750` avg out | `~1.92M` in tok, `~0.48M` out tok (`+10%` retry buffer -> `~2.1M` in / `~0.53M` out) |
| **Estimated API Spend (640 runs + 10% buffer)** | Sonnet 4 (~$3/1M in, $15/1M out) / GPT-4.1 (~$2/1M in, $8/1M out) | **`~$14–$18 USD`** (Sonnet 4) / **`~$8–$11 USD`** (GPT-4.1); set hard cap at `$25 USD` |
| **Execution Duration (`concurrency=1`)** | `~1.5s` retrieval + `~10–15s` API + `~15–25s` Docker test = `~30–40s/run` | **`~5–7 hours`** wall clock |
| **Local Host Resources** | `iMac19,1` (16 GB RAM, `270 GiB` free disk, `80` snapshots cached) | Sufficient (`< 8 GB` RAM at `concurrency=1`) |
