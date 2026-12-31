# GraphLox — Performance & Profiling Report (`v2.2.0-repo-intel`)

**Date**: 2026-12-27  
**Hardware**: Intel Core i9-9900K (8C/16T), 16 GB RAM, macOS 15.8.4 (x86_64, CPU-only)

---

## 1. Real-Repository Indexing & Incremental Sync Timings

Measured directly via `IncrementalSyncEngine` on real SWE-bench repository snapshots (with `persist=False` to preserve snapshot integrity):

| Repository Snapshot | Indexed Files | Graph Nodes | Graph Edges | Integrity Errors | Cold Full Index | Warm Incremental No-Op Sync | Cache Reuse | Speedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `psf/requests` (`requests-1724`) | `75` | `835` | `2,701` | `0` | **`293.8 ms`** | **`38.5 ms`** | `75 / 75` | **`7.6×`** |
| `pylint-dev/pylint` (`pylint-8898`) | `2,192` | `12,321` | `32,154` | `0` | **`2,674.1 ms`** | **`989.5 ms`** | `2,192 / 2,192` | **`2.7×`** |

---

## 2. Engineering Performance Characteristics

- **Bounded Parallel Parsing**: Uses `ThreadPoolExecutor(max_workers=min(8, cpu_count))` for cold multi-file extraction without excessive RAM growth on 16 GB developer machines.
- **Content-Hash Parse Cache**: Unchanged files skip AST/structural parsing entirely during incremental sync (`2,192 / 2,192` reused on `pylint`).
- **Indexed Adjacency & O(1) Lookups**: `RepoGraph` maintains `_out_adj`, `_in_adj`, `_by_file`, and `_by_name` hash maps — avoiding full-graph scans during `callers`, `callees`, `importers`, `shortest_path`, and `affected_nodes`.
- **Atomic Persistence**: `RepoGraphStore.save()` writes via `tempfile` + `os.fsync` + `os.replace` under an `fcntl.flock` exclusive lock, guaranteeing zero partial-write corruption.
- **Warm Retrieval Latency**: `1.84s–3.81s` across multi-thousand-file Python repos (with `FilteredLiteralIndex` cached by `CodeGraph` identity).
