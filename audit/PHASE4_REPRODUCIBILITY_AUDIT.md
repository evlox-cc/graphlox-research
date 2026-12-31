# Phase 4 Reproducibility Audit (Stage 8)

- **GraphLox Commit**: `efcfc1575b89162159012dd3b7c69396669260ee` (`main`) + working-tree `adco_v121` SHA-256 `f19634b9a559774923868da67d52917f17b9b9a7f6def1320c36cd51200ce3be`.
- **Frozen Protocol & Manifest**: Spec 37 (`28ed2633...0fcc8`), `phase_4_dataset_manifest.json` (`feefd925...f144a`, `80` held-out SWE-bench Verified tasks), `swebench_test_patches.json` (`e509efb1...7b3f1`, `80/80`).
- **4 Frozen Core Arms Verified**: `bm25_flat`, `aider_repomap_style`, `adco_v1_1`, `adco_v1_2_1` at budgets `1000` and `4000`, `seed=42`, `temperature=0.0`, `top_p=1.0`, `max_tokens=2048`.
- **Pre-Pilot Git Hygiene Requirement**: Commit the verified engineering & harness hardening changes on a clean branch before executing the formal 10-task frontier pilot so `git rev-parse HEAD` uniquely identifies the executed code.
