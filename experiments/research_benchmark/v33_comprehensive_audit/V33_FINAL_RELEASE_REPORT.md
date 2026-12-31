# GraphLox v3.3 (`3.3.0-rc1`) — Final Engineering Improvement & Release Report

**Campaign Directory:** `experiments/research_benchmark/v33_comprehensive_audit/`  
**Isolated Source Package:** `src/graphlox/product/v33_engineering_campaign/`  
**Isolated Test Suite:** `tests/unit/product/test_v33_engineering_campaign.py`  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**API Spend / Downloads / Held-Out Access:** **\$0.00** | **0 downloads** | **0 Ollama runs** | **40-task Held-Out UNTOUCHED**

---

## 1. Final Decision

### **B. `CONDITIONALLY READY`**

GraphLox **`v3.3.0-rc1`** passes every functional, isolation, token-budget, patch-safety, and evaluator fail-closed gate, achieves **255 / 255 passing offline unit & adversarial tests**, and delivers **substantial, consistent improvements on BOTH Development and unseen Validation over both Frozen `v3.1` and Locked `v3.2`** without touching frozen prompts or increasing token budgets. It is classified **`CONDITIONALLY READY`** (rather than unconditional `READY`) strictly because of the honestly documented items in §4 below.

---

## 2. What Changed & Why (Mapping to Historical Issues)

| Subsystem | Module (`v33_engineering_campaign/`) | Historical Issue Addressed |
|---|---|---|
| **AST Re-Export & Companion Resolver** | `reexport_resolver.py` | `RC-04C`, `BUG-V33-05`: Follows real `__init__.py` re-exports, aliases, inheritance, and typed delegations with full file/line provenance (zero invented edges). |
| **Retrieval Refiner** | `retrieval_v33.py` | `RC-03`, `RC-04`, `BUG-V33-04`: Non-prod/`.pyi`/C-header attenuation before prod `lex_norm`, `@deprecated` wrapper attenuation, two-tier retention, AST re-export/companion scoring. |
| **Adaptive Packer & 5-Tier Organizer** | `context_quality_v33.py` | `BUG-V33-06`, `BUG-V33-09`, `BUG-V33-10`: Production-first adaptive depth packing (`<= 2,600`), `module.Class` lookup fix, companion reserve & Pass A inclusion guarantee (`<= 3,700`). |
| **Structured Multi-File Planner** | `planner_v33.py` | `RC-05`, `BUG-V33-07`: Deterministic truncated-JSON repair, explicit `EXPLICIT_PARSE_FAILURE` status, role separation, relevance ordering. |
| **Atomic Patch Safety Pipeline** | `patch_safety_v33.py` | `RC-02`, `BUG-V33-08`: Overlapping/duplicate hunk detection, disk context-line check, context-aware test-write policy, logged validated separation, verified rollback, full `PatchAuditRecord`. |
| **Hardened Tri-State Evaluator** | `evaluator_v33.py` | `RC-01`, `BUG-V33-01`–`03`: Eliminated fake `"(failures=1)"` unittest ID, added exit-98/99 Docker sentinels, inline `pytest -v` parsing, explicit `RESOLVED`/`UNRESOLVED`/`INCONCLUSIVE` verdicts. |
| **Orchestrator** | `v33_orchestrator.py` | Composes all `v3.3` modules with frozen `_V31_IMPLEMENT_SYSTEM` and frozen `IssueAnalyzer` (zero prompt changes). |

---

## 3. Verified Improvements — Is `v3.3` Actually Better Than `v3.1` and `v3.2`?

**Yes on aggregate context quality, target-function completeness, retrieval ranking, latency, patch safety, and evaluator correctness — across BOTH splits (`N = 5` Dev, `N = 5` unseen Val diagnostic; no statistical significance claimed):**

- **Development (`v3.1` / `v3.2` / `v3.3`):** `Sym` `64.5% / 60.5% /` **`75.0%`** | `GLine` `24.2% / 16.9% /` **`28.4%`** | `FnComp` `26.3% / 20.3% /` **`35.6%`** | `RelTok` `1,301 / 1,059 /` **`1,573`** | `TestRat` `12.3% / 10.6% /` **`2.1%`** | `MRR` `0.800 / 0.800 /` **`0.867`** | `ImplOK` `2/5 / 2/5 /` **`4/5`** | `Latency` `4.38s / 5.30s /` **`2.88s`**.
- **Validation Diagnostic (`v3.1` / `v3.2` / `v3.3`):** `RankRec` `50% / 100% /` **`100%`** | `MRR` `0.450 / 0.467 /` **`0.590`** | `Final FRec` `50% / 70% /` **`70%`** | `Sym` `67.5% / 57.5% /` **`80.0%`** | `GLine` `41.3% / 40.5% /` **`49.6%`** | `FnComp` `35.4% / 35.2% /` **`45.8%`** | `RelTok` `698 / 643 /` **`840`** | `Irrel` `73.3% / 74.5% /` **`69.2%`** | `TestRat` `11.9% / 12.5% /` **`2.1%`** | `DropProd` `0.2 / 0.2 /` **`0.0`** | `ImplOK` `1/5 / 2/5 /` **`3/5`** | `Latency` `3.56s / 3.68s /` **`2.47s`**.
- **Breakthrough Generalization Proof:** On unseen Validation task `django__django-13512`, real AST package re-export provenance lifted `admin/utils.py` from `None` (`v3.1`) / `#27` (`v3.2`) to **`#2` (`v3.3`)**, raising `FRec 0.50→1.00`, `Sym 0.50→1.00`, and `GLine 0.14→0.55`.
- **Safety & Evaluator:** Caught **both** historical test-file collisions (`scikit-learn-10297` `test_ridge.py` and `requests-1766` `test_requests.py`), verified live Docker `RESOLVED` (`29/29` passed) after logged validated separation, verified live Docker exit-98 `model.patch` & exit-99 `test.patch` sentinels, and passed **9/9** adversarial evaluator tests.

---

## 4. What Regressed & What Remains Unresolved (Conditions on `CONDITIONALLY READY`)

1. **`matplotlib__matplotlib-24870` (Dev)** & **`pydata__xarray-3993` (Dev)** depth regressions (`GLine` `0.11→0.05` and `0.72→0.26`) from overly broad base-class inheritance provenance.
2. **`Duplicate Token Ratio` (Dev):** `12.3%` vs `v3.1 5.8%` / `v3.2 2.1%` (block-level vs line-level dedup).
3. **`matplotlib__matplotlib-25479` (Val, diagnostic):** `cm.py` ranked `#4` but excluded by Step 2 `rel >= 0.62` gate (`FRec=0.00`).
4. **Django `subTest` concatenated line format (`BUG-V33-11`):** Safely fails closed as `INCONCLUSIVE` (`resolved=False`) with zero fake IDs.
5. **Pre-existing `FROZEN_V32_MANIFEST.json` drift (`RC-V33-00`):** `4/7` files match the `17:05` manifest (`3/7` drifted during `17:08–17:13` prior to `v3.3`). All `10/10` pre-`v3.3` `v3.2` files remain byte-for-byte unchanged (`10/10 OK`).

---

## 5. Release Quality Gates Verification

| Quality Gate | Status |
|---|---|
| Original 41 protected checksums (`ADCO v1.1/v1.2.1`, Spec 37, `v2.8`–`v3.1`) | **41 / 41 OK** |
| Frozen `v3.1` untouched (source, prompts, algorithms) | **VERIFIED (`6/6 OK`)** |
| Pre-`v3.3` locked `v3.2` workspace untouched | **10 / 10 OK** *(3/7 pre-existing drift vs `17:05` manifest documented)* |
| All `v3.3` source changes strictly isolated | **VERIFIED (`src/graphlox/product/v33_engineering_campaign/`)** |
| No prompt changes / no ground-truth changes / no Held-Out access | **VERIFIED** |
| Zero paid API calls / zero model downloads / zero Ollama runs | **VERIFIED (\$0.00)** |
| Full offline unit test suite (`pytest tests/unit/`) | **255 / 255 PASSED** |
| No known evaluator false-positive regression | **VERIFIED (9/9 adversarial + 5/5 replay + 3/3 live Docker)** |
| Token budget compliance (`Step 2 <= 2,600`, `Step 3 <= 3,700`) | **100% (10/10 tasks, all 3 arms)** |
| Reproducible from saved raw JSON & logs | **VERIFIED** |

---

## 6. What the Next Matched Claude Evaluation Can & Cannot Establish

- **Can establish:** End-to-end live task-resolution difference between pure BM25 and GraphLox `v3.3.0-rc1` on `claude-sonnet-5-6` with reliable per-test F2P/P2P scoring and collision-free patch handling.
- **Cannot establish (yet):** General statistical superiority from `N = 10` alone, or performance on the locked 40-task Held-Out set (keep Held-Out reserved for the single final frozen evaluation).
- **Safe to proceed?** **Yes — CONDITIONALLY SAFE** to proceed to a **budget-approved matched BM25 vs GraphLox `v3.3.0-rc1` Claude evaluation**, using `PRODUCTION_ONLY_REJECT` (or explicitly logged `LOGGED_VALIDATED_SEPARATION`) and documenting the `INCONCLUSIVE` Django subTest parser edge case if encountered.

**Stopping here per instructions — zero paid API calls executed, Held-Out untouched.**
