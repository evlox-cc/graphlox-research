# GraphLox Research Benchmark — Experiment Protocol (v1.0)

**Date**: 2026-12-27  
**Experiment ID**: `research_benchmark_django_10_v1`  
**Repository**: `django/django` (official SWE-bench Verified snapshots)  
**Comparison**: **Condition A (Conventional BM25)** vs **Condition B (GraphLox v2.6)**

---

## 1. Research Questions

- **RQ1**: Does GraphLox v2.6 retrieve more relevant repository context than conventional BM25 across token budgets (`500`, `1,000`, `2,000`, `4,000`, `8,000`)?
- **RQ2**: Does GraphLox v2.6 improve downstream coding-agent task-solving success when paired with an identical local Ollama model?
- **RQ3**: Does GraphLox v2.6 reduce irrelevant context and actual LLM prompt token consumption?
- **RQ4**: What is the retrieval latency and total execution overhead introduced by GraphLox v2.6 compared to conventional BM25?

---

## 2. Hypotheses (Pre-Registered Before Execution)

- **H1 (Relevance)**: GraphLox v2.6 will achieve higher file recall and symbol recall than conventional BM25 at constrained budgets (`1K–4K`), particularly on multi-file bugs requiring cross-module dependency expansion.
- **H2 (Precision / Noise)**: GraphLox's snippet-level source extraction and task-policy traversal will reduce irrelevant file inclusion compared to file/chunk BM25.
- **H3 (Latency Trade-Off)**: GraphLox v2.6 will incur higher cold-indexing latency than BM25, while warm/SQLite-backed query and context latencies will remain competitive (`<2s` on Django).
- **H4 (Task Success — Honest Null Expectation)**: On an Intel x86_64 CPU-only iMac with `qwen2.5-coder:7b` (`Q4_K_M`), model coding capability and raw patch formatting may dominate resolution rate regardless of retrieval arm; negative or tied outcomes will be reported honestly.

---

## 3. Experimental Conditions

### Condition A — Conventional BM25 Baseline (`scripts/bm25_baseline.py`)
- Completely independent of GraphLox graph expansion, graph ranking, and GraphLox task understanding.
- Indexes repository `.py` source files (excluding `.git`, `.graphlox`, caches, binaries) into overlapping line chunks (`60` lines, `15`-line stride) with standard Okapi BM25 (`k1=1.5, b=0.75`).
- Uses the exact same task description, exact same `TiktokenTokenizer` token counter, and exact same token budget (`500`, `1000`, `2000`, `4000`, `8000`).
- Emits deduplicated, disk-verified, line-numbered source blocks with file paths and line ranges.

### Condition B — GraphLox v2.6 (`scripts/graphlox_runner.py`)
- Executes `RepoIntelligenceEngine` (`v2.6.0-repo-intel`, SQLite `sqlite-v1` backend, Context Contract `2.6.0`) **unmodified**.
- Uses its built-in Task Understanding, multi-channel discovery, task-policy graph expansion, exact disk-verified source extraction, and `TiktokenTokenizer` budget enforcement.
- Zero benchmark-specific tuning or ranking overrides.

---

## 4. Controlled Variables & Anti-Leakage Safeguards

- **Same repository checkout & exact base commit** per task (`32` local SWE-bench snapshots; `10` selected deterministically by ascending `task_id`).
- **Strict Ground-Truth Isolation**: `tasks/tasks_public.json` contains ONLY `task_id`, `repository_id`, `base_commit`, `snapshot_path`, and `task_description`. Gold files, gold symbols, test files, and `fail_to_pass_tests` are stored separately in `datasets/ground_truth_eval_only.json` and NEVER passed to either retrieval runner or Ollama.
- **Fair Ollama Configuration (Phase 6)**:
  - Model: `qwen2.5-coder:7b` (`digest: dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, `Q4_K_M`, `7.6B`).
  - Identical system prompt, user prompt template, `temperature=0`, `top_p=1`, `seed=42`, `num_ctx=8192`, `num_predict=2048`.
  - Deterministic seeded A/B order randomization (`seed=42`) per task; isolated git worktrees for patch application and Docker SWE-bench test execution.

---

## 5. Evaluation Metrics & Limitations

- **Retrieval Metrics (Phase 5)**: File Precision, File Recall, File F1, Symbol Recall (substring/exact match of gold symbols in retrieved snippets & symbols), Context Tokens (`TiktokenTokenizer`), Relevant vs Irrelevant Files, Cold & Warm Retrieval Latency (ms).
- **Important Methodological Limitation**: Gold-patch changed files (`expected_files_evaluation_only`) are a lower-bound proxy for relevant context; supporting files (base classes, callers, configs) are often genuinely needed to solve a bug even if unedited by the gold patch. Both precision and recall are therefore interpreted with this caveat.
- **Sample Size Limitation**: 10 Django tasks constitute a controlled pilot, not a statistically powered multi-repository claim.
