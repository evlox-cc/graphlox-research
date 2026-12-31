# GraphLox v2.7 — Scalability, Latency & Memory Performance Report

**Date**: 2026-12-27  
**Host**: Intel Core i9-9900K (`8C/16T`, `x86_64`), `16 GB` RAM, macOS `15.8.4`, Python `3.12.16`, SQLite `3.55.0`  
**Raw Telemetry**: `experiments/research_benchmark/v27/profiling/v27_scalability_profile.json`

---

## 1. Multi-Repository Measured Comparison (`v2.3` vs `v2.6` vs `v2.7`)

| Repository | Metric | v2.3 (JSON) | v2.6 (SQLite) | **v2.7 (SQLite + BM25F)** | v2.7 vs v2.6 / v2.3 |
|---|---|---:|---:|---:|---|
| **`psf/requests`** (`75` files, `835` nodes, `1,002` units) | Cold Index | `245.9 ms` | `320.6 ms` | `473.4 ms` | `+152.8 ms` (adds BM25F) |
| | Warm No-Op Sync | `39.6 ms` | `16.8 ms` | **`17.4 ms`** | Parity (`2.3×` vs v2.3) |
| | Cold / Warm Context (`4K`) | `45.9 ms` | `39.2 ms` | **`27.3 ms` / `21.3 ms`** | **`1.84×` faster than v2.6** |
| | Total Storage | `1.90 MB` | `1.37 MB` | `2.20 MB` (`1.38`+`0.82`) | Compact |
| | Index / Query Peak RSS | `129.4 MB` | `119.5 MB` | **`113.2 MB` / `102.0 MB`** | **`-21.2%` query RSS** |
| **`pylint-dev/pylint`** (`1,455` files, `10,106` nodes, `10,891` units) | Cold Index | `2,189.8 ms` | `2,915.6 ms` | `3,813.9 ms` | `+0.9s` (adds BM25F) |
| | Warm No-Op Sync | `1,022.4 ms` | `334.8 ms` | **`349.2 ms`** | Parity (`2.9×` vs v2.3) |
| | Cold / Warm Context (`4K`) | `248.9 ms` | `255.3 ms` | **`162.8 ms` / `155.2 ms`** | **`1.65×` faster than v2.6** |
| | Total Storage | `25.80 MB` | `15.16 MB` | `22.08 MB` (`15.12`+`6.96`) | `-14.4%` vs v2.3 JSON |
| | Index / Query Peak RSS | `375.1 MB` | `140.6 MB` | **`162.1 MB` / `107.4 MB`** | **`-71.4%` query RSS vs v2.3** |
| **`django/django`** (`2,989` files, `48,866` nodes, `176,792` edges, `52,170` units) | Cold Index | `12,280.4 ms` | `13,496.5 ms` | `20,994.4 ms` | `+7.5s` (adds 52K-unit BM25F) |
| | Warm No-Op Sync | `3,742.4 ms` | `1,208.9 ms` | **`1,278.2 ms`** | Parity (`2.93×` vs v2.3) |
| | **Cold / Warm Context (`4K`)** | `~12,000` / `982.0 ms` | `~4,600` / `1,059.9 ms` | **`459.1 ms` / `281.1 ms`** | **`3.77×` faster warm, `~10×` faster cold than v2.6!** |
| | Total Storage | `128.10 MB` | `89.76 MB` | `124.94 MB` (`89.12`+`35.82`) | Still `< v2.3` JSON alone |
| | **Index / Query Peak RSS** | `1,327.1 MB` | `343.6 MB` | **`477.7 MB` / `113.8 MB`** | **`-91.4%` query RSS (`11.7×` lower than v2.3!)** |
| | Referential Integrity Errors | `0` | `0` | **`0`** | `100%` clean |

---

## 2. v2.7 Stage-Level Latency Profile (Lazy SQLite Path, `_graph is None`)

| Repository | `understand_ms` | `lexical_bm25f_ms` | `graph_rank_ms` | `context_pack_ms` | Total Warm Context (`4K`) | Lazy Graph Unloaded? |
|---|---:|---:|---:|---:|---:|:---:|
| `psf/requests` | `0.15` | `1.99` | `3.41` | `12.96` | **`21.11 ms`** | **Yes** |
| `pylint-dev/pylint` | `0.10` | `13.48` | `9.48` | `115.21` | **`154.98 ms`** | **Yes** |
| `django/django` | `0.12` | **`16.45`** | **`87.13`** | **`76.87`** | **`280.78 ms`** | **Yes** |

*(The remaining ~100 ms in `django/django` warm context is `get_file_hashes_lazy()` reading 2,989 SHA-256 rows from `files` table for strict live freshness checks, which could be further cached in-process on unchanged DB `mtime` if desired.)*

---

## 3. Profiling Optimization Validated
- During initial profiling on `django/django`, `v2.7` warm context was `502.7 ms` because `context()` called `get_stats_lazy()` (which ran a `176,792`-edge dangling-edge check) solely to fetch `built_at_utc`.
- Replacing that call with an O(1) `get_meta_value_lazy("built_at_utc")` read cut warm `django/django` context latency from `502.7 ms` → **`281.1 ms`** (`-44.1%`) with **zero change to retrieval scoring, selection, or output bytes**.
- Peak query memory stays at **`113.8 MB`** on full `django/django`, well within the 16 GB Intel iMac budget.
