# GraphLox v3.2.0 — Reproducibility Guide

**Frozen Release Manifest:** `experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json`  
**Git Commit:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Environment Requirements
- **OS / Architecture:** macOS `15.8.4` (`x86_64`) or Linux x86_64 with Docker (`>= 24.x`, tested on `29.10.2`) for official SWE-bench Verified images.
- **Python Virtual Environment:** `.venv/bin/python` (`Python 3.12.16`, `pytest 9.2.0`).
- **Credentials (for Phase 5/6 hosted runs only):** Store `export ANTHROPIC_API_KEY="sk-ant-..."` in git-ignored `.env.local` (`chmod 600 .env.local`). Never commit secrets.

---

## 2. Reproducing Offline Verification (`$0.00` Spend)

```zsh
cd /Users/asifrec/Desktop/graphlox

# 1. Verify all 245 offline unit & integration tests
.venv/bin/pytest tests/unit/ -q --tb=short

# 2. Verify all 48/48 protected & frozen checksums + Phase 5 dry-run
.venv/bin/python experiments/research_benchmark/v32_final_release/run_matched_bm25_vs_v32.py \
  --split development --arm both --dry-run
.venv/bin/python experiments/research_benchmark/v32_final_release/run_matched_bm25_vs_v32.py \
  --split validation --arm both --dry-run
```

---

## 3. Running Authorized Phase 5 Matched A/B & Phase 6 Held-Out (ONLY After Explicit Approval)

```zsh
cd /Users/asifrec/Desktop/graphlox
set -a && source .env.local && set +a

# Phase 5A: Development matched BM25 vs GraphLox v3.2.0 (est. ~$1.00, hard cap $2.50)
.venv/bin/python experiments/research_benchmark/v32_final_release/run_matched_bm25_vs_v32.py \
  --split development --arm both --token-budget 3200 --max-tasks 5 --approve-spend-usd 2.50

# Phase 5B: Validation matched BM25 vs GraphLox v3.2.0 (cumulative hard cap $2.50)
.venv/bin/python experiments/research_benchmark/v32_final_release/run_matched_bm25_vs_v32.py \
  --split validation --arm both --token-budget 3200 --max-tasks 5 --approve-spend-usd 2.50

# Phase 6: Final untouched 40-task Held-Out evaluation (ONLY after Phase 5 review & explicit approval!)
.venv/bin/python experiments/research_benchmark/v32_final_release/run_matched_bm25_vs_v32.py \
  --split held_out --arm both --token-budget 3200 --max-tasks 40 --approve-spend-usd 12.00
```

All API usage is logged per request in `api_usage_ledger.jsonl` with fail-closed pre-call cost reservation.
