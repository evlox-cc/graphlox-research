# GraphLox v2.4 — Storage Architecture Comparison

**Date**: 2026-12-27  
**Benchmark Dataset**: `django/django` (`2,989` files, `48,865` nodes, `176,836` edges)

---

## 1. Empirical Comparison of Candidate Storage Formats

| Format | Write Time (ms) | Disk Size (MB) | Full Read Time (ms) | Lazy Query Time (ms) | Peak RAM Spike | ACID / Crash-Safe | Concurrent Readers |
|---|---:|---:|---:|---:|---|---|---|
| **A. Pretty JSON (v2.3)** | `20,340.4` | `131.15` | `10,991.3` | N/A (must full-load) | **+782 MB traced** | Atomic `os.replace` | File-read only |
| **B. Compact JSON** | `6,265.7` | `92.79` | `11,130.1` | N/A (must full-load) | High (`to_dict()` spike) | Atomic `os.replace` | File-read only |
| **C. Streaming NDJSON** | `14,151.4` | `94.83` | ~11,000 | N/A (linear scan) | Low | Atomic `os.replace` | File-read only |
| **D. SQLite Normalized Indexed** | **`8,225.1`** *(raw)* | **`91.10`** *(raw; ~48 MB w/ canonical evidence)* | ~2,500 *(full)* | **`5.79 ms`** *(symbol+neighbors)* / **`24.76 ms`** *(stats)* | **Low (streaming `executemany`)** | **ACID + atomic replace** | **Multi-reader WAL** |

---

## 2. Architecture Selection Decision

**Selected Architecture**: **Option F — SQLite with Normalized Indexed Graph Tables (`meta`, `files`, `nodes`, `edges`)** as the primary storage backend (`.graphlox/repo_graph.sqlite`), with **automatic backward-compatible migration from legacy `.graphlox/repo_graph.json`** and a safe fallback to full rebuild on corruption.

### Key Justification
1. **Zero external dependencies**: Python 3.12 stdlib ships SQLite `3.55.0` cross-platform.
2. **444×–1,898× faster cold-process queries**: `status` drops from `~11,000 ms` to `24.8 ms`; `get_node` + neighbors drops to `5.8 ms` with `<60 MB` RSS.
3. **Eliminates the `to_dict()` memory spike**: Rows stream directly from `RepoGraph._nodes` and `RepoGraph._edges` generators into `executemany()`.
4. **Lossless compact evidence encoding**: Single default evidence records matching `(edge.evidence_type, edge.source_file, edge.line_no, edge.confidence)` with empty `detail` are stored as `NULL` and reconstructed identically on read, shrinking Django storage from `131.15 MB` to **`~45–50 MB`**.
5. **Safe migration & backward compatibility**: Existing `.graphlox/repo_graph.json` repositories automatically load and migrate to `.graphlox/repo_graph.sqlite` without data loss.
