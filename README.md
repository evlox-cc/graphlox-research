# GraphLox Research Archive

Historical research, experiments, benchmarks, frozen specifications, and experimental implementations for **GraphLox** — preserved independently from the **GraphLox by EVLOX** (`https://evlox.cc`) production developer tool (`~/Desktop/graphlox`).

> **Important:** This repository is a **historical research archive**. It is **NOT** required to install, run, or develop the GraphLox production product.

---

## Research Objectives
GraphLox research investigated whether dependency-aware, graph-based code context optimization (ADCO) reduces LLM input context while preserving relevant code coverage and software engineering task performance compared against conventional lexical baselines (e.g., BM25, repo-map style).

## Directory Layout
| Directory | Contents |
|---|---|
| `research/` | Frozen specifications (ADCO v1.1, ADCO v1.2.1, Spec 37), dataset manifests, and historical execution outputs |
| `experiments/` | Offline benchmarks, pilot runners, `v2.6`–`v3.3` research benchmark campaigns, and raw evaluation logs |
| `audit/` | Historical point-in-time engineering and readiness audits |
| `phase4-execution/` | Phase 4 execution packet (originally `GraphLox_Phase4_Execution_Package/`) |
| `historical-implementations/` | Archived `adco_v13/` prototype and `product/v28`–`v33` historical candidate packages |
| `benchmarks/` | Preserved copies of `live_eval/`, `pilot/`, and `benchmarks/` runners |
| `historical-tests/` | Unit tests corresponding to archived `adco_v13` and `v28`–`v33` implementations |
| `frozen-specifications/` | Navigation index to frozen research specifications |
| `manifests/` | Navigation index to integrity & checksum manifests |
| `datasets/` | Navigation index to frozen dataset manifests |
| `reports/` | Navigation index to major historical evaluation reports |
| `archive-index/` | Full content index, SHA-256 copy verification stats, and preservation report |

## Git History Preservation
Original repository history from `graphlox` (commits `5bd9499`, `f80cc5d`, `efcfc15`) is preserved locally under the read-only Git ref `origin-history`. See `archive-index/SEPARATION_PRESERVATION_REPORT.md` for which files were tracked in Git versus untracked on disk at separation time.

## Reproduction Notes
- Historical experiments are preserved verbatim; **not all experiments are runnable standalone** without the matching historical environment, local repository snapshots, Docker SWE-bench images, or external API credentials.
- No live API calls or benchmark claims are implied by archiving these files.
- See `LICENSE` (Apache-2.0, copied unchanged from the source repository).
