# GraphLox v3.1 — Context Window & Runtime Investigation (`4096` vs `8192`)

**Campaign:** `v31_model_context_campaign`  
**Date:** 2026-12-28  
**Hardware:** Intel iMac19,1, Intel Core i9-9900K (8C/16T), 16 GB RAM (`17,179,869,184` bytes), macOS 15.8.4, CPU-only inference (`100% CPU`, `llamacpp` via Ollama `0.40.26`).  
**Model:** `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e`, 7.6B parameters).

---

## 1. Native Model & Ollama Runtime Limits

Verified directly from `http://127.0.0.1:11434/api/show` and `ollama show qwen2.5-coder:7b`:

| Parameter | Measured Value |
|---|---|
| Model architecture | `qwen2` (`28` layers, `28` attention heads, **`4` KV heads** — GQA 7:1) |
| Embedding dimension | `3,584` (`feed_forward_length = 18,944`) |
| Native training `context_length` | **`32,768` tokens** |
| Modelfile default `num_ctx` | Unset (`None` — Ollama defaults to 2048/4096 unless passed per request) |
| `v3.0` configured `num_ctx` | `4,096` tokens |
| `v3.1` Phase 3 tested `num_ctx` | `8,192` tokens |

Because Qwen2.5-Coder 7B uses Grouped-Query Attention with only **4 KV heads**, doubling `num_ctx` from `4,096` to `8,192` increases loaded memory by only **+0.4 GB** (`5.1 GB` -> `5.5 GB`), making `8,192` fully feasible on this 16 GB iMac without swapping.

---

## 2. Empirical Truncation Verification (Controlled Probe)

We tested Ollama `0.40.26` with an identical **4,249-token** synthetic Python prompt containing `START_MARKER_ALPHA_999` at token 0 and `END_MARKER_OMEGA_777` at the end, asking *"What is the START_MARKER?"*:

| Runtime `num_ctx` | Ollama `prompt_eval_count` | `eval_count` | Recalled `START_MARKER_ALPHA_999`? | Wall Latency | `ollama ps` Size / Processor |
|---:|---:|---:|---|---:|---|
| `4096` | **2,050** (silently shifted!) | 32 | **NO** — reported only `END_MARKER_OMEGA_777` | 57.64 s | `5.1 GB` / `100% CPU` |
| `8192` | **4,249** (0 dropped) | 8 | **YES** — exact `"START_MARKER_ALPHA_999"` | 105.02 s | `5.5 GB` / `100% CPU` |

**Critical runtime finding:** When a prompt exceeds `num_ctx`, Ollama (`llamacpp`) does **not** return an error and does **not** truncate at `num_ctx - 1`; it **silently discards the leading half of the prompt** (`4,249 -> 2,050` tokens), erasing instructions and early code blocks while returning HTTP 200.

---

## 3. Per-Call Token Audit of All 10 Frozen `v3.0` Runs (`44` Calls)

Comparing exact `tiktoken` (`cl100k_base`) prompt lengths against Ollama's reported `prompt_eval_count` across all 10 `v3.0` runs proves **zero calls exceeded `4,096`**:

| Split | Task ID | Step 1+3 `tiktoken` (approx) | Attempt 0 `tiktoken` | Attempt 0 Ollama `prompt_eval_count` | Qwen/Tiktoken Ratio | Attempt 0 `eval_count` | Max `prompt + eval` | Truncated at `4096`? |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Dev | `django__django-16256` | 2,810 | 2,305 | 2,712 | 1.18× | 544 | 3,256 | No |
| Dev | `matplotlib__matplotlib-24870` | 2,618 | 2,807 | 3,065 | 1.09× | 232 | 3,297 | No |
| Dev | `pydata__xarray-3993` | 2,001 | 1,812 | 2,105 | 1.16× | 88 | 2,193 | No |
| Dev | `pytest-dev__pytest-8399` | 1,969 | 2,371 | 2,796 | 1.18× | **1,024** | 3,820 | No (`num_predict` cap) |
| Dev | `scikit-learn__scikit-learn-10297` | 2,336 | 2,237 | 2,544 | 1.14× | **1,024** | 3,568 | No (`num_predict` cap) |
| Val | `astropy__astropy-8707` | 2,305 | 2,132 | 2,461 | 1.15× | 206 | 2,667 | No |
| Val | `django__django-13512` | 1,939 | 2,154 | 2,401 | 1.11× | 256 | 2,657 | No |
| Val | `matplotlib__matplotlib-25479` | 3,083 | 2,344 | 2,619 | 1.12× | 369 | 3,164 | No |
| Val | `psf__requests-1766` | 2,441 | 2,261 | 2,592 | 1.15× | 401 | 2,993 | No |
| Val | `pydata__xarray-3095` | 2,224 | 2,290 | 2,656 | 1.16× | **1,024** | 3,680 | No (`num_predict` cap) |

Qwen's BPE tokenizer uses **`1.14×` more tokens** than `cl100k_base` on Python source (`1.09×–1.18×`). Thus `num_ctx=4096` imposes a real hard ceiling of **~2,600 `tiktoken` tokens** for source context once system instructions (`~200`), plan (`~250`), and `1,024` completion tokens are reserved — which forced `v3.0` to use cramped budgets (`2000 + 600`) that dropped full functions (e.g., `build_digest_header`).

---

## 4. Secondary Retrieval Dilution Audit (`1-Pass 2000` vs `v3.0 0.72/0.28 Split`)

| Split | Task ID | 1-Pass `2000` File Recall | `v3.0` 2-Pass (`1440+560`) Recall | Files Evicted by `0.72` Split | Files Added by Secondary Pass |
|---|---|---:|---:|---|---|
| Dev | `django__django-16256` | 0.50 | 0.50 | — | `django/core/exceptions.py` |
| Dev | `matplotlib__matplotlib-24870` | **1.00** | **0.50** | **`lib/matplotlib/contour.py` (GOLD!)** | `plot_types/arrays/contour.py`, `extern/agg24...h` |
| Dev | `pydata__xarray-3993` | 1.00 | 1.00 | — | `xarray/core/computation.py` |
| Dev | `pytest-dev__pytest-8399` | **1.00** | **0.50** | **`src/_pytest/python.py` (GOLD!)** | `testing/test_nose.py` |
| Dev | `scikit-learn__scikit-learn-10297` | 1.00 | 1.00 | — | `__init__.py`, `least_angle.py` |
| Val | `astropy__astropy-8707` | 0.00 | **0.50** | — | **`astropy/io/fits/header.py` (GOLD!)** |
| Val | `django__django-13512` | 0.50 | 0.50 | — | `tests/invalid_models_tests/test_models.py` |
| Val | `matplotlib__matplotlib-25479` | 0.00 | 0.00 | `colormap_reference.py` | `colormap-manipulation.py`, `_axes.py` |
| Val | `psf__requests-1766` | 1.00 | 1.00 | — | `test_requests.py` |
| Val | `pydata__xarray-3095` | 0.50 | 0.50 | `xarray/core/pycompat.py` | — |

**Verified finding:** Splitting `2000` tokens into `0.72 / 0.28` caused a **-20.0 pp gold-file recall regression on Dev** (`90% -> 70%`) by evicting #3 ranked gold files (`contour.py`, `python.py`) in favor of example scripts, test files, and vendored C++ headers.

---

## 5. Phase 3 Controlled Experiment: Frozen `v3.0` at `4096` vs `8192` (Dev-5)

Running the **exact unmodified Frozen `v3.0` orchestrator**, prompts, retrieval budgets (`2000 + 600`), and `qwen2.5-coder:7b` model with **only `num_ctx` changed from `4096` to `8192`**:

| Metric | Frozen `v3.0` (`num_ctx=4096`) | Frozen `v3.0` (`num_ctx=8192`) | Delta |
|---|---:|---:|---:|
| Exploration File Recall | 70.0% | 70.0% | 0.0 pp |
| Plan Gold-File Recall | 60.0% | 60.0% | 0.0 pp |
| Valid & Applied Patches | 2 / 5 (40%) | **3 / 5 (60%)** | +20 pp (`+1`: `xarray-3993`) |
| Existing Base-Repo Tests Passed | 2 / 5 (40%) | 2 / 5 (40%) | 0 pp |
| Official Docker Executed | 2 / 5 (40%) | **3 / 5 (60%)** | +20 pp |
| **Official `fail_to_pass` Resolved** | **0 / 5 (0%)** | **0 / 5 (0%)** | **0 pp** |
| Mean Prompt / Completion Tokens | 7,208 / 1,526 | 7,309 / 1,742 | +1.4% / +14.1% |
| Mean Wall Latency | 386.3 s | 436.0 s | +49.7 s (+12.9%) |
| Ollama Loaded Memory (`ollama ps`) | 5.1 GB | 5.5 GB (`peak RSS 5,356.7 MB`) | +0.4 GB (+7.8%) |

### Task-Level Difference (`pydata__xarray-3993`)
The only task whose behavior changed between `4096` and `8192` was `pydata__xarray-3993`: at `8192`, Attempt 0 emitted an applied single-line edit (`dim = coord_var.dims[0]` -> `coord = coord_var.dims[0]`) instead of a no-op. However, that edit left `dim` undefined downstream in `_integrate_one`, failing 19 existing tests, and Attempts 1–2 collapsed back into `SEARCH == REPLACE` no-ops despite receiving the Docker traceback.

### Conclusion from Phase 2 & Phase 3
`num_ctx=8192` is **100% hardware-feasible** on this iMac (`5.5 GB` RAM, `+0.4 GB` over `4096`) and prevents silent leading-prompt truncation above `~3,500` tiktoken tokens. However, **increasing `num_ctx` from `4096` to `8192` alone does NOT resolve any SWE-bench `fail_to_pass` task (`0 / 5`)** on `qwen2.5-coder:7b`.
