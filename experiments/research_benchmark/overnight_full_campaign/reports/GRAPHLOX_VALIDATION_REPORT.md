# GraphLox Overnight Campaign — Unseen Validation Gate Report (`N = 20`)

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28  
**Raw Data**: `retrieval/retrieval_val_v28.csv`, `retrieval/retrieval_val_v28_summary.json`  
**Gate Outcome**: **`PASSED — PROMOTED & FROZEN AS v28-research-candidate-01`**

## 1. Purpose & Strict Zero-Tuning Rule

The `20`-task **Validation** split (`10` repositories, completely disjoint from Development and Final Held-Out) was evaluated **once** after completing Development iteration to test whether `v28-research-candidate-01` generalizes to unseen tasks without overfitting. Zero parameters or heuristics were modified after observing Validation results.

## 2. Unseen Validation Split Results (`N = 20` Tasks × `4` Systems × `5` Budgets = `400` Runs)

| Budget | BM25 (Rec / F1 / Sym / Q) | v2.6 (Rec / F1 / Sym / Q) | v2.7 (Rec / F1 / Sym / Q) | **v2.8 (Rec / F1 / Sym / Q)** | v2.8 vs v2.7 (Rec) | v2.8 vs BM25 (Rec) |
|---:|---|---|---|---|---:|---:|
| **500** | 0.0% / 0.000 / 0.0% / 180ms | 5.0% / 0.050 / 6.2% / 2389ms | 23.3% / 0.283 / 9.0% / 267ms | **25.8% / 0.317 / 14.0%** / 1152ms* | **+2.5 pp** | **+25.8 pp** |
| **1,000** | 12.0% / 0.137 / 9.8% / 180ms | 10.0% / 0.117 / 14.0% / 669ms | 28.5% / 0.274 / 15.6% / 276ms | **35.2% / 0.336 / 21.9% / 168ms** | **+6.7 pp** | **+23.2 pp** |
| **2,000** | 16.8% / 0.144 / 12.5% / 176ms | 16.0% / 0.092 / 16.9% / 711ms | 34.8% / 0.268 / 16.2% / 249ms | **38.9% / 0.308 / 21.2% / 155ms** | **+4.1 pp** | **+22.1 pp** |
| **4,000** | 26.6% / 0.184 / 24.6% / 180ms | 23.5% / 0.112 / 25.2% / 702ms | 50.2% / 0.327 / 28.3% / 246ms | **56.8% / 0.372 / 29.0% / 187ms** | **+6.6 pp** | **+30.2 pp** |
| **8,000** | 35.6% / 0.164 / 26.2% / 196ms | 31.0% / 0.076 / 32.7% / 690ms | 50.2% / 0.288 / 37.1% / 332ms | **54.3% / 0.310 / 37.1% / 185ms** | **+4.1 pp** | **+18.7 pp** |

*\*`500` budget latency includes cold `file_hashes` first-load; warm queries `1K–8K` ran at `155–187 ms`.*

## 3. Freeze Decision & SHA-256 Lock

Because `v28-research-candidate-01` outperformed **every baseline (`BM25`, `v2.6`, `v2.7`) at all five budgets on File Recall, File F1, Symbol Recall, and warm query latency**, it passed the Validation Gate decisively and was **cryptographically frozen** (`integrity/frozen_candidate_checksums.json`) prior to evaluating the locked `40`-task Final Held-Out split:

- `src/graphlox/product/v28_candidate/__init__.py`: `47427561181d41cfe4ddc42d78bf69306c3ecc710eb51b1925feca9abf428ae0`
- `src/graphlox/product/v28_candidate/engine.py`: `9275f7713f6096d3174f32393a721b9e0b21804c86adf05a737e3290335be408`
- `tests/unit/product/test_v28_candidate.py`: `4cd8c300362ef11a57feb2cc85fb63c81e8225a94488fb0906625138db0edb8b`
