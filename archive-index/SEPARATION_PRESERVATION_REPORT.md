# Separation & Preservation Report (`SEPARATION_PRESERVATION_REPORT.md`)

**Date:** 2026-12-31  
**Source Repository:** `/Users/asifrec/Desktop/graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Archive Repository:** `/Users/asifrec/Desktop/graphlox-research`  
**Operation Mode:** **Non-destructive copy + SHA-256 verification** (originals intentionally preserved in `graphlox` pending explicit deletion approval)

---

## Status Scorecard
| Check | Status | Evidence |
|---|---|---|
| Research directory created on Desktop | **PASS** | `/Users/asifrec/Desktop/graphlox-research` (`242 GiB` free beforehand) |
| All research files copied preserving timestamps | **PASS** | `11,681` files (`6,299.87 MB`, `18` transient `__pycache__`/`.pyc` skipped) |
| Source vs destination SHA-256 verification | **PASS** | **`0` mismatches across `11,681` files** |
| Original Git history preserved | **PARTIAL** | All `3` original commits (`5bd9499`, `f80cc5d`, `efcfc15`) preserved under `refs/heads/origin-history`; `11,389` untracked files had no prior Git history to preserve |
| Frozen `V33_FROZEN_MANIFEST.json` verified in archive | **PASS** | **`9/9 OK`** |
| Frozen `v2.8–v3.1` integrity manifests verified in archive | **PASS** | `v2.8` `3/3`, `v28-CR` `6/6`, `v2.9` `6/6`, `v3.0` `9/9`, `v3.1` `6/6` |
| `FROZEN_V32_MANIFEST.json` in archive | **PARTIAL** | `4/7` match (exact expected pre-existing `RC-V33-00` drift from `2026-12-29 17:08–17:13 IST`) |
| Product independence (`graphlox` requires no `graphlox-research`) | **PASS** | `0` references to `graphlox-research` in `graphlox/src/` |
| Original research removed from `graphlox` | **BLOCKED** *(intentional)* | Left intact per rule 14 & dependency map: 8 tests read `research/`/`experiments/` and CLI `eval`/`pilot`/`benchmark` import `live_eval`/`pilot`/`benchmarks`. Safe to prune only after explicit approval & test/CLI decoupling. |
| No remote push / no public exposure | **PASS** | Zero remotes configured in `graphlox-research`; nothing pushed |

## Why `experiments/` Was `6.3 GB` vs `69.77 MB` Reported Earlier
Earlier `git ls-files --others --exclude-standard` excluded **gitignored** files (such as `*.sqlite` benchmark indexes and `*.jsonl` raw logs under `experiments/`). Copying via `os.walk` + `shutil.copy2` preserved **all** gitignored research databases and raw logs too, ensuring zero evidence loss!

## Remaining Manual Steps (If Desired Later)
- Once you confirm you want to slim down `/Users/asifrec/Desktop/graphlox`, remove the untracked archived copies (`audit/`, `GraphLox_Phase4_Execution_Package/`, `src/graphlox/product/v28–v33/`, `src/graphlox/adco_v13/`, and their matching `historical-tests`) and decouple `live_eval`/`pilot`/`benchmarks` + 8 test fixtures.
- Do NOT publish `graphlox-research` publicly before scrubbing `/Users/asifrec` paths and manually inspecting `pallets__flask-5014/*.json`.
