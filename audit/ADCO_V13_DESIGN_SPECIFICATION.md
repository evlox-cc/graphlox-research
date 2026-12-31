# ADCO v1.3 — Design Specification (Context Efficiency Research)

**Version**: `adco_v1_3` (Experimental Research Package: `src/graphlox/adco_v13/`)  
**Reference Baseline**: Frozen `adco_v1_2_1` (`src/graphlox/adco_v121/`, unmodified)

---

## 1. Architecture Overview

`src/graphlox/adco_v13/` implements three strictly decoupled, independently toggleable context-efficiency modules plus a cumulative multi-turn agent accounting & oracle pilot harness:

| Module | Responsibility | Independent Strategies |
|---|---|---|
| `config.py` | Frozen immutable `ADCOv13Config` + `V0`–`V7` ablation presets | Full serialization (`to_dict()`) of all flags & thresholds |
| `edge_renderer.py` | **RQ-A**: Compact & selective dependency-edge rendering | `A: VERBOSE_V121`, `B: COMPACT_QNAME`, `C: GROUPED_ADJACENCY`, `D: TOP_K_COMPACT` |
| `test_selector.py` | **RQ-B**: Task-aware test-file relevance policy | `A: V121_DEFAULT`, `B: TASK_INTENT_FILTER`, `C: RELEVANCE_GATED`, `D: CONDITIONAL_UTILITY` |
| `stopping_policy.py` | **RQ-C**: Precision-aware early stopping | `A: V121_BUDGET_FILL`, `B: MARGINAL_GAIN_FLOOR`, `C: COVERAGE_AWARE`, `D: COMBINED_PRECISION` |
| `engine.py` | `ADCOv13Engine`: orchestrates candidate intelligence, test policy, greedy selection with stopping policy, and edge rendering | `V0` delegates directly to reference `ADCOv121Assembler` for 100% parity |
| `agent_accounting.py` | **RQ-D & RQ-E**: Multi-turn cumulative token accounting, Equal-Budget vs Natural-Exploration comparison, Oracle-Context pilot, and 11-class failure taxonomy | Offline-tested; live LLM calls gated on explicit user approval |
| `experiments.py` | Reproducible offline experiment runner for RQ-A, RQ-B, RQ-C, and full `V0`–`V7` ablation | Persists `configs/`, `raw/`, `metrics/`, `checksums/` under `experiments/adco_v13/` |

---

## 2. Formal Variant Definitions

### RQ-A: Dependency-Edge Rendering (`edge_renderer.py`)
- **Variant A (`VERBOSE_V121`)**: Existing `render_edge_line()` format (`src_id -> tgt_id [type, conf]`). Preserves 100% edges.
- **Variant B (`COMPACT_QNAME`)**: Uses short disambiguated qualified names: `<src_qname> -<rel_type>-> <tgt_qname>`. Preserves 100% edges, direction, and relation type.
- **Variant C (`GROUPED_ADJACENCY`)**: Groups outgoing edges by `(src_qname, rel_type)`: `<src_qname> -> <rel_type>: <tgt1>, <tgt2>, ...`. Preserves 100% edges, direction, and relation type with minimal repetition.
- **Variant D (`TOP_K_COMPACT`)**: Separate **selection policy** (not merely formatting). Ranks induced edges by `score(e) = 0.5 * (rel_u + rel_v) + 0.3 * (ppr_u + ppr_v) + 0.2 * rel_type_weight`, retains top `edge_top_k` (default `12`) edges rendered in grouped adjacency format, and explicitly records omitted edge count.

### RQ-B: Task-Aware Test-File Selection (`test_selector.py`)
A symbol is classified as a test symbol iff `symbol_type == SymbolType.TEST` or its normalized relative path is under `tests/` / `test/` or filename matches `test_*.py` / `*_test.py`.
- **Strategy A (`V121_DEFAULT`)**: Unmodified v1.2.1 weighting (`1.0×`).
- **Strategy B (`TASK_INTENT_FILTER`)**: Retains full weight (`1.0×`) when `task_kind == TaskKind.TEST` or prompt explicitly mentions test files/test functions; otherwise excludes non-explicit test symbols from the non-mandatory candidate pool (`0.0×` utility).
- **Strategy C (`RELEVANCE_GATED`)**: Keeps test symbols only when they have strong direct relevance (`lexical >= test_relevance_threshold` [default `0.45`] OR explicit requirement match OR `task_kind == TaskKind.TEST`), otherwise down-weights by `test_downweight_factor` (`0.15×`).
- **Strategy D (`CONDITIONAL_UTILITY`)**: Down-weights test symbols (`0.20×`) unless `task_kind == TaskKind.TEST` or the test directly tests (`TESTS` edge) a selected Tier-3 implementation symbol and total test tokens remain under `max_test_budget_share` (`0.15`).

### RQ-C: Precision-Aware Early Stopping (`stopping_policy.py`)
Early stopping is **never permitted** before at least `min_tier3_callables` (`1`) primary callable/type is selected at Tier 3 (preserving mandatory implementation anchor).
- **Strategy A (`V121_BUDGET_FILL`)**: Reference v1.2.1 (`epsilon_util = 1e-5`, `gamma_cov = 0.90`).
- **Strategy B (`MARGINAL_GAIN_FLOOR`)**: Stops (`marginal_gain_floor_v13`) when best candidate density `dF / dc < min_marginal_density` (calibrated default `0.0020` utility/token) OR `dF < min_marginal_gain` (`0.05`).
- **Strategy C (`COVERAGE_AWARE`)**: Computes identifier-focused coverage `Cov_ident` over `EXPLICIT_CONSTRAINT`, `FILE_PATH`, `STACK_FRAME`, and `CODE_IDENTIFIER` requirements (excluding noisy prose keywords), and stops (`coverage_sufficiency_v13`) once `Cov_ident >= ident_coverage_target` (`0.75`) AND `dependency_tier2_complete` AND `>= 1` Tier-3 callable selected.
- **Strategy D (`COMBINED_PRECISION`)**: Stops (`combined_precision_stop`) when EITHER `COVERAGE_AWARE` triggers OR (`MARGINAL_GAIN_FLOOR` triggers AND at least `min_blocks_before_stop` [`4`] blocks are selected) OR next best candidate adds zero new file/requirement coverage with density `< 0.0035`.

---

## 3. Full `V0`–`V7` Ablation Matrix

| Variant | Compact Edges (`GROUPED_ADJACENCY`) | Task-Aware Tests (`TASK_INTENT_FILTER`) | Precision Stopping (`COMBINED_PRECISION`) |
|---|---|---|---|
| **V0** | No (`VERBOSE_V121`) | No (`V121_DEFAULT`) | No (`V121_BUDGET_FILL`) |
| **V1** | **Yes** | No | No |
| **V2** | No | **Yes** | No |
| **V3** | No | No | **Yes** |
| **V4** | **Yes** | **Yes** | No |
| **V5** | **Yes** | No | **Yes** |
| **V6** | No | **Yes** | **Yes** |
| **V7** | **Yes** | **Yes** | **Yes** |
