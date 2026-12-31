# GraphLox v2.3 — Phase 9 Scalability & Performance Report

**Date**: 2026-12-27  
**Host**: Intel Core i9-9900K (8C/16T), 16 GB RAM, macOS 15.8.4 (x86_64, CPU-only).

## Real-Repository Measured Performance

| Repository | Files | Nodes | Edges | Integrity Errors | Cold Index | Warm No-Op Sync | 1-File Edit Sync | 10-File Edit Sync | Storage Size | Query Latency | Context Latency | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `psf/requests` | `75` | `835` | `2,701` | `0` | `245.9 ms` | `39.6 ms` | `117.4 ms` (`1` reparsed) | `133.1 ms` (`10` reparsed) | `1.9 MB` | `13.1 ms` | `45.9 ms` | `129.4 MB` |
| `pylint-dev/pylint` | `2,192` | `12,321` | `32,154` | `0` | `2,189.8 ms` | `1,022.4 ms` | — | — | `25.8 MB` | `241.3 ms` | `248.9 ms` | `375.1 MB` |
| `django/django` | `2,989` | `48,865` | `176,836` | `0` | `12,280.4 ms` | `3,742.4 ms` | — | — | `128.1 MB` | `934.7 ms` | `982.0 ms` | `1,327.1 MB` |

## Scalability Findings
- **Strengths**: Sub-second query/context latency even on full `django/django` (`48,865` nodes, `176,836` edges) with `0` integrity errors and `1.33 GB` peak RSS.
- **Bottleneck Identified**: `RepoGraphStore` writes pretty-printed JSON (`indent=2`), reaching `128.1 MB` on `django/django`; switching to compact JSON or SQLite for large repositories (>50K nodes) would cut disk footprint ~3× and warm load/save latency substantially.
