# GraphLox v3.3 — Context Packing & Final Serialized Prompt Quality Audit

**Raw Evidence:** `experiments/research_benchmark/v33_comprehensive_audit/v33_3way_retrieval_and_context_raw.json`  
**Implementation:** `src/graphlox/product/v33_engineering_campaign/context_quality_v33.py`  
**Strict Token Limits:** **Step 2 `<= 2,600` tokens** | **Step 3 `<= 3,700` tokens** (**100% compliant across all 30 runs**; zero budget increases).

---

## 1. All 13 Mandatory Metrics — Final Serialized Model Prompt (Step 2 → Step 3)

### A. Development Split (`N = 5`, Tuning Split)

| # | Metric | Frozen `v3.1` | Locked `v3.2` | **Candidate `v3.3`** | `v3.3` vs `v3.1` | `v3.3` vs `v3.2` |
|---:|---|---:|---:|---:|---:|---:|
| — | *Step 2 Packed Gold-File Recall (`<= 2600`)* | 100.0% | 100.0% | **100.0%** | `0.0 pp` | `0.0 pp` |
| — | *Step 2 Gold-Line Coverage (`<= 2600`)* | 24.2% | 16.9% | *(see raw JSON)* | — | — |
| 1 | **Final Gold-File Recall** | 100.0% | 100.0% | **100.0%** | `0.0 pp` | `0.0 pp` |
| 2 | **Final Gold-Symbol Recall** | 64.5% | 60.5% | **75.0%** | **+10.5 pp** | **+14.5 pp** |
| 3 | **Final Gold-Line Coverage** | 24.2% | 16.9% | **28.4%** | **+4.2 pp** | **+11.5 pp** |
| 4 | **Relevant Production-Code Tokens (mean)** | 1,301 | 1,059 | **1,573** | **+20.9%** | **+48.5%** |
| 5 | **Irrelevant Token Ratio (mean)** | **45.3%** | 51.7% | 50.0% | `+4.7 pp` | **-1.7 pp** |
| 6 | **Test-Code Token Ratio (mean)** | 12.3% | 10.6% | **2.1%** | **-10.2 pp** | **-8.5 pp** |
| 7 | **Duplicate Token Ratio (mean)** | 5.8% | **2.1%** | 12.3% | `+6.5 pp` | `+10.2 pp` |
| 8 | **Final Serialized Context Tokens (`/3700`)** | 2,282 | 2,037 | **3,232** | `+950` tok | `+1,195` tok |
| 9 | **Mean Selected Files** | 3.6 | 5.2 | **4.6** | `+1.0` | `-0.6` |
| 10 | **Target Fn Completeness (executable lines)** | 26.3% | 20.3% | **35.6%** | **+9.3 pp** | **+15.3 pp** |
| 11 | **Step 2→3 Dropped Prod Files** | 0.0 | 0.0 | **0.0** | `0` | `0` |
| 12 | **Token-Budget Compliance (`<= 3700`)** | 5 / 5 | 5 / 5 | **5 / 5** | 100% | 100% |
| 13 | **Contains Required Implementation (`ImplOK`)** | 2 / 5 | 2 / 5 | **4 / 5** | **+2 tasks** | **+2 tasks** |

### B. Validation Split (`N = 5`, Diagnostic Only — Unseen, NOT Tuned!)

| # | Metric | Frozen `v3.1` | Locked `v3.2` | **Candidate `v3.3`** | `v3.3` vs `v3.1` | `v3.3` vs `v3.2` |
|---:|---|---:|---:|---:|---:|---:|
| — | *Step 2 Packed Gold-File Recall (`<= 2600`)* | 50.0% | **80.0%** | 70.0% | **+20.0 pp** | `-10.0 pp` |
| 1 | **Final Gold-File Recall** | 50.0% | **70.0%** | **70.0%** | **+20.0 pp** | `0.0 pp` |
| 2 | **Final Gold-Symbol Recall** | 67.5% | 57.5% | **80.0%** | **+12.5 pp** | **+22.5 pp** |
| 3 | **Final Gold-Line Coverage** | 41.3% | 40.5% | **49.6%** | **+8.3 pp** | **+9.1 pp** |
| 4 | **Relevant Production-Code Tokens (mean)** | 698 | 643 | **840** | **+20.3%** | **+30.6%** |
| 5 | **Irrelevant Token Ratio (mean)** | 73.3% | 74.5% | **69.2%** | **-4.1 pp** | **-5.3 pp** |
| 6 | **Test-Code Token Ratio (mean)** | 11.9% | 12.5% | **2.1%** | **-9.8 pp** | **-10.4 pp** |
| 7 | **Duplicate Token Ratio (mean)** | 12.3% | **8.5%** | 8.6% | **-3.7 pp** | `+0.1 pp` |
| 8 | **Final Serialized Context Tokens (`/3700`)** | 2,462 | 2,451 | **2,562** | `+100` tok | `+111` tok |
| 9 | **Mean Selected Files** | 3.8 | 5.8 | **4.2** | `+0.4` | `-1.6` |
| 10 | **Target Fn Completeness (executable lines)** | 35.4% | 35.2% | **45.8%** | **+10.4 pp** | **+10.6 pp** |
| 11 | **Step 2→3 Dropped Prod Files** | 0.2 | 0.2 | **0.0** | **-0.2 (0 dropped!)** | **-0.2 (0 dropped!)** |
| 12 | **Token-Budget Compliance (`<= 3700`)** | 5 / 5 | 5 / 5 | **5 / 5** | 100% | 100% |
| 13 | **Contains Required Implementation (`ImplOK`)** | 1 / 5 | 2 / 5 | **3 / 5** | **+2 tasks** | **+1 task** |

*(Per-task Step 2 token counts, expanded symbol counts, and full serialized prompt token counts including issue/plan framing are recorded verbatim in `v33_3way_retrieval_and_context_raw.json`.)*

---

## 2. Key Structural Wins & Remaining Trade-Offs

- **Zero Step 2 → Step 3 Production Drops (`DropProd = 0` on 10 / 10 tasks):** On `pydata__xarray-3095` (where `v3.2` silently evicted `indexing.py` during Step 3), `AdaptiveContextOrganizerV33`'s companion reserve and Pass A missing-file guarantee retained 100% of Step 2 production files inside `3,515 / 3,700` tokens.
- **`TestRat` slashed ~5× (`12.3% → 2.1%` Dev; `11.9% → 2.1%` Val):** Production-first slot partitioning prevented test suites from stealing slots `#1–#2` from production implementations.
- **`module.Class` AST Lookup Fix (`BUG-V33-09`):** `sklearn-10297` jumped from `259 → 1,443` relevant tokens (`Irrel 87.0% → 51.4%`).
- **Remaining Honest Limitations:**
  1. **`matplotlib__matplotlib-24870` (Dev):** `GLine 0.11 → 0.05`, `RelTok 1,109 → 542`, `Irrel 0.45 → 0.85` (driven by noisy inheritance links promoting `axes/_axes.py` and `cm.py`).
  2. **`pydata__xarray-3993` (Dev):** `GLine 0.72 → 0.26`, `RelTok 2,575 → 1,910` (still `FRec=1.00`, `Sym=1.00`, `FnComp=0.786`, `ImplOK=True`).
  3. **`Duplicate Token Ratio` (Dev):** Rose from `5.8% (v3.1) / 2.1% (v3.2)` to `12.3% (v3.3)` because block-level overlap dedup (`>= 0.75`) keeps partially overlapping Tier 1 and Tier 3 spans. Line-level subtraction in `v3.4` can drive this toward `0%`.
  4. **`matplotlib__matplotlib-25479` (Val, diagnostic):** `cm.py` (`#4`) was excluded from Step 2 by `rel >= 0.62`, keeping `FRec=0.00`.
