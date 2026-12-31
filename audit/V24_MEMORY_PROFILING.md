# GraphLox v2.4 — Memory Profiling Report

**Date**: 2026-12-27  
**Target Repository**: `django/django` (`2,989` files, `48,865` nodes, `176,836` edges)  
**Host**: Intel Core i9-9900K (8C/16T), 16 GB RAM, macOS 15.8.4 (Python 3.12.16, CPU-only)

---

## 1. Per-Phase Memory & Latency Breakdown (`tracemalloc` + `ru_maxrss`)

| Pipeline Stage | Elapsed (ms) | Traced Current (MB) | Traced Peak (MB) | Process Peak RSS (MB) | Key Finding |
|---|---:|---:|---:|---:|---|
| 1. Repository Discovery | `4,800.2` | `1.1` | `2.9` | `65.3` | Negligible memory footprint (`~0.37 KB/file`). |
| 2. Polyglot Parsing (`2,989` files, 1T w/ `tracemalloc`) | `21,928.2` | `46.5` | `60.9` | `207.0` | `~15.6 KB/file` for `FileParseResult` dataclasses. |
| 3. Cross-File Resolution + `RepoGraph` Build | `30,518.7` | `156.2` | `181.2` | `494.8` | Steady-state `RepoGraph` after freeing `parse_results`: **`126.4 MB`** traced (`2,587 B/node`, `560 B/object`). |
| 4A. **v2.3 Pretty JSON Write (`indent=2`)** | **`20,340.4`** | — | **`963.5`** | **`1,855.2`** | **Primary memory hotspot (+782 MB traced / +1,360 MB RSS spike)!** |

---

## 2. Root-Cause Diagnosis of the 1.3–1.8 GB Peak RSS

The profiling disproves the hypothesis that graph parsing or in-memory `RepoGraph` objects caused the >1.3 GB memory spike:
1. The entire in-memory `RepoGraph` for `django/django` (`48,865` nodes + `176,836` edges + adjacency indexes) consumes only **`126.4 MB`** traced heap (`~495 MB` RSS including interpreter and transient resolver dicts).
2. **`RepoGraph.to_dict()` + `json.dumps(..., indent=2)`** materializes:
   - A massive nested Python dictionary duplicating all `48,865` nodes, `176,836` edges, and `176,836+` nested `evidence_records` dicts (`~450 MB` transient Python objects).
   - A `131.15 MB` pretty-printed UTF-8 string in memory before writing to disk.
3. On warm reads, `json.loads()` similarly allocates a full temporary dict tree (`10,991 ms`) before constructing `RepoGraph`, even for single-symbol or status queries.

---

## 3. Optimization Targets Established by Profiling

1. **Eliminate `to_dict()` + `json.dumps()` serialization spike** by streaming rows directly into indexed SQLite tables.
2. **Eliminate redundant default `evidence_records` JSON blobs** (lossless canonical single-evidence reconstruction) to cut storage size ~2.5–3×.
3. **Enable lazy SQLite queries** (`status`, `get_node`, `get_neighbors`, `callers`, `callees`, `importers`, `tests`, `query`) so cold-process queries never load the full graph into RAM.
4. **Short-circuit warm no-op syncs** when `cur_hashes == prev_hashes` and storage integrity passes, avoiding redundant full resolution and rewrite.
