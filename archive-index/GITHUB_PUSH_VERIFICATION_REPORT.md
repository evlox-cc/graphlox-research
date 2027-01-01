# GitHub Push Verification Report — Research (`GITHUB_PUSH_VERIFICATION_REPORT.md`)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox-research`  
**Remote:** `origin` → `https://github.com/evlox-cc/graphlox-research.git`  
**Preserved History:** `refs/heads/origin-history` (`5bd9499`, `f80cc5d`, `efcfc15`)  
**Large-File Optimization:** `experiments/**/retrieval/indexes/` (including `1` file `> 100 MB` and `50+` files `50–100 MB`), `*.sqlite*`, and `*.lock` remain **preserved locally on disk** and excluded from GitHub upload via `.gitignore`.  
**Push Status:** **BLOCKED IN NON-INTERACTIVE SANDBOX** (run from your interactive Terminal).

## Run in Your Terminal to Complete Push
```bash
cd /Users/asifrec/Desktop/graphlox-research
git push -u origin main
git push origin origin-history
```
Then verify:
```bash
git status
git remote -v
git branch -vv
git log --oneline --all -5
```
