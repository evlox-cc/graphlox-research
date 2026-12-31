# GraphLox Overnight Campaign — Reproducibility Guide

**Campaign ID**: `graphlox_overnight_20261228` | **Date**: 2026-12-28

## 1. Environment & Versions

- **Repository**: `/Users/asifrec/Desktop/graphlox`
- **Python**: `.venv/bin/python` (Python `3.12.16`)
- **Hardware**: Intel Core i9-9900K (8 physical / 16 logical cores), 16 GB RAM, macOS 15.8.4 (`x86_64`)
- **Docker**: Docker Engine `29.10.2` (`80/80` official SWE-bench Verified images cached locally)
- **Local LLM**: Ollama `qwen2.5-coder:7b` (`Q4_K_M`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`)
- **Snapshots**: `/Users/asifrec/phase4_swebench_snapshots/` (`80/80` git repositories)
- **Official Held-Out Test Patches**: `research/phase4_execution/swebench_test_patches.json["test_patches"]` (`80/80`)

## 2. Cryptographic Checksums (All Verified Intact)

- **11 Protected Research Artifacts**: `experiments/research_benchmark/environment/protected_checksums.json` (verified `11/11` at start, every checkpoint, and completion; log in `integrity/checksums_log.jsonl`).
- **Frozen `v28-research-candidate-01` Checksums** (`integrity/frozen_candidate_checksums.json`):
  - `src/graphlox/product/v28_candidate/__init__.py`: `47427561181d41cfe4ddc42d78bf69306c3ecc710eb51b1925feca9abf428ae0`
  - `src/graphlox/product/v28_candidate/engine.py`: `9275f7713f6096d3174f32393a721b9e0b21804c86adf05a737e3290335be408`
  - `tests/unit/product/test_v28_candidate.py`: `4cd8c300362ef11a57feb2cc85fb63c81e8225a94488fb0906625138db0edb8b`

## 3. Exact Commands to Reproduce Every Result

```bash
cd /Users/asifrec/Desktop/graphlox

# 1. Run complete offline unit test suite (227 tests)
.venv/bin/pytest tests/unit/ -q --tb=short

# 2. Reproduce full 1,600-run multi-repo retrieval benchmark (80 tasks x 4 systems x 5 budgets)
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/retrieval/run_retrieval_80.py \
  --splits development,validation,final_heldout \
  --systems A_bm25_baseline,B_graphlox_v26,C_graphlox_v27,D_graphlox_v28 \
  --tag all_1600

# 3. Reproduce formal paired statistical analysis (Wilcoxon + 95% bootstrap CI + Holm-Bonferroni)
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/statistics/run_stats.py

# 4. Reproduce 560-run multi-repository ablation study (40 tasks x 7 variants x 2 budgets)
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/ablations/run_ablations_40.py

# 5. Reproduce 3-trial repeated scalability & memory profiling (requests, pylint, django)
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/performance/run_scalability_repeated.py

# 6. Reproduce 30-run local Ollama + official SWE-bench test_patch Docker evaluation
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/model_evaluation/local_ollama_official_eval.py \
  --split development --budget 2000 --stage-tag ollama_dev_10 --checkpoint-name CHECKPOINT_01 --max-tasks 10

# 7. Resume funded OpenRouter frontier model evaluation (once OpenRouter credits are added)
export OPENROUTER_API_KEY="<your-key>"
.venv/bin/python experiments/research_benchmark/overnight_full_campaign/model_evaluation/openrouter_campaign_runner.py \
  --split development --systems A_bm25_baseline,D_graphlox_v28 \
  --models primary,comparison --budget 4000 --stage-tag openrouter_dev_10 --checkpoint-name CHECKPOINT_OR_01
```
