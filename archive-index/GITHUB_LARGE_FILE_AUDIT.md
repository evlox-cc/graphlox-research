# GitHub Large-File Audit (`GITHUB_LARGE_FILE_AUDIT.md`)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox-research`  
**`git-lfs` installed:** No (`git-lfs` not available on this host)

---

## 1. Summary
- **Total size on disk:** `~6.30 GB` (`11,681+` files)
- **Files `> 100 MB` (GitHub hard limit):** **`1`** (`experiments/research_benchmark/overnight_full_campaign/retrieval/indexes/sympy__sympy-22080/repo_graph.sqlite`, **`103 MB`**, untracked)
- **Files `50–100 MB` (GitHub warning):** **`50+`** `repo_graph.sqlite` files inside `experiments/research_benchmark/*/retrieval/indexes/` (untracked)
- **Transient SQLite/Lock files:** `190` `*.sqlite-shm`, `190` `*.sqlite-wal`, `101` `*.lock`

## 2. Classification & Recommended Git Treatment
- **What these large files are:** Reproducible, derived SQLite graph/lexical index caches (`repo_graph.sqlite`, `hybrid_lexical.sqlite`) built during retrieval benchmark runs from checked-out SWE-bench snapshots.
- **Are they original research results/specs?** **No** — the research evidence (JSON/JSONL records, patches, reports, manifests, specs, and historical implementations) is stored separately in small text/JSON/Python/Markdown files (`~42 MB` total).
- **Recommended treatment:**
  1. **Keep all `experiments/**/retrieval/indexes/` files preserved locally on disk** (do NOT delete them).
  2. **Exclude `experiments/**/retrieval/indexes/`, `*.sqlite`, `*.sqlite-wal`, `*.sqlite-shm`, and `*.lock` via `.gitignore`** so GitHub receives the complete, reproducible `~42 MB` research archive cleanly without `git-lfs` or `> 100 MB` push rejections.
