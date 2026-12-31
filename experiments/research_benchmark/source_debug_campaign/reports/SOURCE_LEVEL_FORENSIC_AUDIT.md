# GraphLox — Source-Level Forensic Audit

**Date**: 2026-12-28 | **Git HEAD**: `efcfc1575b89162159012dd3b7c69396669260ee` (`main`)  
**Protected Checksums**: `11 / 11` protected research + `3 / 3` frozen v2.8 + `6 / 6` frozen v28-CR verified intact before audit.

---

## 1. End-to-End Source Pipeline Trace

```text
Task input
 -> IncrementalSyncEngine.sync() (`src/graphlox/product/sync.py:134-301`)
 -> RepoGraphStore._save_sqlite() (`src/graphlox/product/storage.py:276-362`)  <-- BOTTLENECK #1: Full 60MB rewrite on 1-file edit!
 -> HybridLexicalStore / IncrementalLexicalStore (`v28_coding_reliability/incremental_lexical.py`)
 -> CandidateV28Engine / CodingReliabilityEngine._rank()
 -> CodingContextPacker.pack() (`v28_coding_reliability/context_builder.py:249-330`) <-- BOTTLENECK #2: per_file_cap=0.48 starved 4K file recall!
 -> Prompt generation -> Ollama `qwen2.5-coder:7b` (`Q4_K_M`, temp=0, seed=42)
 -> extract_search_replace_blocks() (`v28_coding_reliability/patch_pipeline.py:25-30`) <-- BOTTLENECK #3: rigid `>>>END` regex missed `<<<END`!
 -> compile_search_replace_to_diff() -> validate_unified_diff_strict()
 -> apply_patch_in_isolated_worktree() (`git apply --check` + `git apply`)
 -> run_official_swebench_docker_eval() (`git apply model.patch && git apply official_test.patch && test_cmd`)
```

---

## 2. Exact Source-Level Defects Confirmed Directly in Code & Raw Logs

### Defect A — `storage.py:276-362` (`RepoGraphStore._save_sqlite`): Full SQLite Graph Rewrite on Every Edit
- **Line-level proof**: `RepoGraphStore._save_sqlite()` allocates a fresh temp SQLite file and executes `executemany` over ALL `36,146` nodes and ALL `126,920` edges plus rebuilding all `7` SQLite indexes (`~4,200 ms` on `django/django`), even when `IncrementalSyncEngine` reparsed only `1` file!

### Defect B — `v28_coding_reliability/context_builder.py:250-255` (`per_file_cap = 0.48` at 4K + repeated `ast.parse`)
- **Line-level proof**: Setting `per_file_cap = int(token_budget * 0.48)` (`1,920` tokens/file) and `max_single_span = 140` at `4,000` tokens allowed files #1 and #2 to consume `~95%` of the budget, evicting gold files at ranks #3–#4 and causing a **`-7.9 pp` 4K file-recall regression** (`54.5% -> 46.6%` across `N = 80` tasks).
- Additionally, `_drill_down_python_spans()` called `ast.parse("\n".join(lines))` inside the inner `for c in cands[:6]:` loop (up to 6× per file!), inflating query latency from `~155 ms` to `~380 ms`.

### Defect C — `v28_coding_reliability/patch_pipeline.py:25-30` (`_SR_BLOCK_RE`): Rigid Delimiter Grammar & Missing Degenerate-Response Diagnostics
- **Raw-log proof (`heldout5_final/matplotlib__matplotlib-14623`)**: `qwen2.5-coder:7b` emitted exact verbatim lines from `lib/matplotlib/axes/_base.py`, but wrote `<<<END` before `===` and `<<<END` at the end instead of `>>>END`. `_SR_BLOCK_RE` returned `0` blocks (`No SEARCH/REPLACE edit blocks extracted`)!
- **Raw-log proof (`val5_gate/matplotlib__matplotlib-25479` & `dev10/mwaskom__seaborn-3187`)**: `7B` entered a degenerate infinite repetition loop (`_cmap_name_to_visible[name] = cmap visible` repeated 20+ times) and truncated without closing `>>>END` — neither was classified separately from syntax errors.
- **Raw-log proof (`heldout5_final/django__django-14631`)**: Edits #1, #2, #4 matched verbatim while Edits #3 and #5 missed; no explicit `partial_failure_rolled_back` or per-edit `EditDiagnostic` telemetry existed.

### Defect D — Applied-But-Failed Tasks (`12` Official Docker Executions Inspected Line-by-Line)
- `matplotlib__matplotlib-24870` (`v28-CR:P3`, Dev): Passed **`65/66`** tests; failed ONLY `test_bool_autolevel` because `per_file_cap=0.68` at 2K starved the 2nd gold file `contour.py` (`FRec = 0.50`) so model edited `_tricontour.py` alone!
- `django__django-13512` (`v28-CR:P3`, Val): Passed **`34/35`** tests; failed 1 Unicode `ensure_ascii` assertion because `django/forms/fields.py` was not retrieved (`FRec = 0.00`), so model edited `db/models/fields/json.py`.
- `django__django-14631` (`v2.8:P1`, Held-Out): Passed **`117/120`** tests; failed 3 `FileField` tests because 2nd gold file `django/forms/boundfield.py` was missing (`FRec = 0.50`).
- `scikit-learn__scikit-learn-10297` (`v28-CR:P1` vs `P3`, Dev): `P1` passed `28/29` (forgot param in `def __init__` signature); `P3` fixed both signature & body and passed **`29/29` (`RESOLVED_F2P = True`)**!
- `pydata__xarray-3993` (`v28-CR:P1`, Dev, `FRec = 1.00`): Model had BOTH gold files yet wrote wrong condition inside `_integrate_one` (`19` tests failed — genuine 7B reasoning error).
- `pytest-dev__pytest-8399` (`v28-CR:P3`, Dev): Model renamed `setUpClass` to `_setUpClass` instead of prefixing fixture name (`5` tests failed — genuine 7B reasoning error).
