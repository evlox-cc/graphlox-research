# GraphLox Overnight Campaign — Development Fix Log (`v28-research-candidate-01`)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Isolated Package**: `src/graphlox/product/v28_candidate/` (`CANDIDATE_V28_VERSION = "2.8.0-rc1"`)  
**Regression Tests**: `tests/unit/product/test_v28_candidate.py` (all `227/227` unit tests pass; `v2.6` and `v2.7` completely untouched)

## 1. Strict Split Discipline

Every root cause diagnosed and fixed in `v28-research-candidate-01` was derived **exclusively** from:
1. Prior forensic evidence (`GRAPHLOX_FORENSIC_AUDIT.md`, RC-03..RC-06), and
2. Failure inspection on the **20-task Development split** (`manifests/tasks_public_80.json` where `split == "development"`).

Neither the **Validation (20)** nor the **Final Held-Out (40)** split was inspected during development.

## 2. Implemented Changes & Motivation

| Change | Root Cause | Exact Engineering Implementation | Dev-Split Evidence |
|---|---|---|---|
| **2-Letter English Prose Stopword Filter** | `RC-03` | `CandidateV28LexicalStore.search_bm25f_v28()` strips 27 English 2-letter stopwords (`am,an,as,at,be,by,do,if,in,is,it,of,on,or,so,to,up,we...`) while preserving technical 2-letter code tokens (`db,id,pk,fk,os,io,tz,qs,re,js,ts,ui`). Reuses existing `hybrid_lexical.sqlite` read-only when present. | Eliminated spurious noise matches on short English prepositions in issue text |
| **Clean Verbatim `SOURCE:` Blocks** | `RC-04` | `CandidateV28ContextPacker._render_file_block_clean()` moves enclosing-class context into the `SYMBOLS: ... \| ENCLOSING:` header and emits strictly contiguous, 100% verbatim `SOURCE (lines S-E):` blocks with zero synthetic `# enclosing class` lines inside source code. | Verified by unit test; prevents unified-diff line-offset corruption |
| **Budget-Adaptive Graph Weight** | `RC-05` | `_adaptive_weights_for_budget()` scales `(w_lex, w_graph)` cleanly by budget: `(0.88, 0.12)` for `<=1K`, `(0.82, 0.18)` for `<=2K`, `(0.72, 0.28)` for `>=4K`. | Preserved high lexical precision at `500–2K` while retaining full cross-file graph boost at `4K–8K` |
| **Mtime-Keyed `file_hashes` Cache** | `RC-06` | `CandidateV28Engine._get_file_hashes_cached()` caches `get_file_hashes_lazy()` keyed on `repo_graph.sqlite` `st_mtime`, while still verifying live disk SHA-256 on every selected file. | Cut warm query latency on Dev @ 4K from `279 ms` (v2.7) to **`153 ms`** (faster than BM25 `167 ms`) |
| **Cross-File-Only Graph Boost** | `RC-08` | `_rank_v28()` skips self-loops (`nb_id == seed_id`) and same-file edges (`nb_fp == seed_fp`) during graph expansion. | Stopped recursive helpers (e.g., `pylint/utils/utils.py:get_rst_section`) from inflating their own graph score |
| **Vendored Directory Attenuation** | `RC-09` | `_is_vendored_path()` applies `0.65` attenuation to `/vendor/`, `/_vendor/`, `/third_party/`, `/packages/urllib3/`, `/packages/chardet/` unless explicitly mentioned in the query. | Prevented vendored `urllib3` copies from crowding out first-party code (`psf__requests-1921`) |
| **Non-Production Support & Tight-Budget Test Attenuation** | `RC-10` | `_is_non_prod_support_path()` applies `0.60` attenuation to `/doc/`, `/docs/`, `/examples/`, `/tutorials/`, `/bench/`, `/asv_bench/`, `/scripts/` unless mentioned in the query; tight-budget (`<=1K`) non-test tasks attenuate tests at `0.68`. | Stopped `doc/conf.py`, `examples/`, `tutorials/`, `asv_bench/` from occupying primary slots on `xarray-6992`, `matplotlib-24870`, `pytest-8399`, `sklearn-10297` |

## 3. Iterative Development Split Progression (`N = 20` Tasks)

| Budget | BM25 (Dev) | v2.6 (Dev) | v2.7 (Dev) | v2.8 Iter 1 (RC-03..09) | **v2.8 Final (+RC-10)** | Gain vs v2.7 | Gain vs BM25 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **500** | 5.0% / 0.067 | 18.8% / 0.187 | 21.7% / 0.275 | 15.8% / 0.208 | **20.8% / 0.258** | -0.9 pp | **+15.8 pp** |
| **1,000** | 17.5% / 0.217 | 16.2% / 0.168 | 24.6% / 0.240 | 27.1% / 0.265 | **33.3% / 0.332** | **+8.7 pp** | **+15.8 pp** |
| **2,000** | 27.1% / 0.248 | 20.0% / 0.164 | 27.1% / 0.228 | 30.8% / 0.262 | **35.8% / 0.302** | **+8.7 pp** | **+8.7 pp** |
| **4,000** | 40.8% / 0.276 | 27.5% / 0.142 | 38.3% / 0.259 | 45.8% / 0.292 | **48.3% / 0.315** | **+10.0 pp** | **+7.5 pp** |
| **8,000** | 56.2% / 0.251 | 40.4% / 0.160 | 47.1% / 0.273 | 52.1% / 0.280 | **54.6% / 0.297** | **+7.5 pp** | -1.6 pp (F1 +0.046) |

Development gate cleared cleanly → promoted to unseen Validation Gate with zero further changes.
