# GraphLox v2.7 Autonomous Investigation & Engineering Work Log

- **Start Time**: `2026-12-27 18:36 +05:30`
- **End Time**: `2026-12-27 19:40 +05:30`
- **Repository**: `/Users/asifrec/Desktop/graphlox` (`main`, `HEAD = efcfc1575b89162159012dd3b7c69396669260ee`)

## Completed Stage Log

| Stage | Activity | Status | Key Evidence / Outcome |
|---:|---|---|---|
| 1 | Environment & Checkpoint 1 checksum verification | **DONE** | `11 / 11` exact match; created `experiments/research_benchmark/v27/` |
| 2 | Full v2.6 forensic audit & profiling | **DONE** | `21/27` misses = ranking saturation + alphabetical tie-break; `96.7%` latency in O(N) `query()`; `14.8` vs `54.2` avg lines; test-file hypothesis disproved (`29.3% < 35.8%`) |
| 3 | Graphify architectural comparison | **DONE** | Source-verified audit (`v0.9.130`, `27692ddc`) mapped into adopt/reject decisions |
| 4 | Root-cause report | **DONE** | `GRAPHLOX_V26_FORENSIC_ROOT_CAUSE_AUDIT.md` + `GRAPHIFY_GRAPHLOX_ARCHITECTURE_COMPARISON.md` |
| 5 | v2.7 architecture design | **DONE** | `GRAPHLOX_V27_ARCHITECTURE.md` (SQLite packed BM25F + literal index + evidence-weighted hub-damped graph + file-coherent context packer) |
| 6 | v2.7 isolated implementation | **DONE** | Created `src/graphlox/product/v27/{__init__,lexical_index,hybrid_ranking,context_packer,engine}.py`; added `--engine v26|v27` to CLI & MCP (default `v26` untouched); Checkpoint 2 checksums `11 / 11` |
| 7 | Comprehensive v2.7 & full regression testing | **DONE** | `tests/unit/product/test_v27_hybrid_engine.py` (all 20 dimensions); `225 / 225` passed; Checkpoint 3 checksums `11 / 11` |
| 8 | 150-run retrieval comparison (`BM25` vs `v2.6` vs `v2.7`) | **DONE** | Blind first-shot: **v2.7 #1 File Recall, #1 File F1, #1 Symbol Recall at ALL 5 budgets (`500`–`8K`)** (`49.5%` recall / `0.362` F1 / `31.7%` sym @ 4K) |
| 9 | Per-task analysis & 100-run isolated ablations | **DONE** | Graph expansion boosts all metrics at 4K; literals & evidence weighting add `+5pp` recall at 2K; `django-12325` regression analyzed honestly |
| 10 | 30-run 3-way model-assisted evaluation (`qwen2.5-coder:7b`) | **DONE** | `30 / 30` completed (`0` timeouts); applied/passed-existing: BM25 `4/3`, v2.6 `0/0`, v2.7 `2/2` (incl. `django-11532` `157/157 OK`; `6/10` v2.7 hunk-arithmetic validation failures analyzed) |
| 11 | Multi-repo scalability & memory profiling | **DONE** | Fixed zero-math `get_meta_value_lazy` overhead; `django/django` warm context `281.1 ms` (`3.77×` faster than v2.6), query peak RSS `113.8 MB` (`11.7×` lower than v2.3) |
| 12 | Final documentation, full test suite & Checkpoint 4 checksums | **DONE** | All 8 reports + raw CSV/JSON/logs written; `227 / 227` tests passed; Checkpoint 4 checksums `11 / 11 EXACT MATCH`; Phase 1 & Phase 6 artifacts preserved untouched |

## Outstanding Blockers
- Official SWE-bench held-out `test_patch` diffs for `django__django-10554`..`12406` are not present locally (Docker runs verify existing `pass_to_pass` suites only).
- Live external IDE MCP clients (`claude`, `cursor`, `code`) are not installed on this host (`BLOCKED`).
