# GitHub Research Release Preparation Report (`GITHUB_RESEARCH_RELEASE_PREPARATION_REPORT.md`)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox-research`  
**Status:** **PREPARED — AWAITING CONFIRMATION BEFORE COMMITTING OR PUSHING**

---

## 1. Repository & Integrity Status
- **Git branch:** `main` (unborn, `0` commits on `main`; original 3 commits preserved under `refs/heads/origin-history`)
- **Remote:** None configured yet
- **Proposed target:** `https://github.com/EVLOX/graphlox-research.git` (**PRIVATE**)
- **Proposed commit:** `chore: organize GraphLox research archive`
- **Verified contents:** `11,681` files (`6,299.87 MB`, `0` SHA-256 mismatches), `V33_FROZEN_MANIFEST` (`9/9 OK`), `v2.8–v3.1` integrity manifests (`30/30 OK`).

## 2. Size & Security Notes Before Pushing
- **`experiments/` size (`~6.26 GB`):** Includes large SQLite benchmark indexes and raw logs. GitHub rejects individual files `> 100 MB` and warns `> 50 MB` — verify whether any single file exceeds GitHub's `100 MB` limit before committing/pushing.
- **Paths:** `119` research/audit files contain `/Users/asifrec/...` local paths; keep repository **PRIVATE**.
- **Push status:** **NOT PUSHED** (awaiting `EVLOX/graphlox-research` repo creation/confirmation and commit/push approval).
