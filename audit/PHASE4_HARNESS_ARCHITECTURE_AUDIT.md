# Phase 4 Harness Architecture Audit (Stage 2)

**Flow Verified in `src/graphlox/live_eval/`**:
`LiveEvalTask` (`dataset.py`) -> `ArmContextExtractor.extract()` (`agent.py`, 4 frozen arms: `bm25_flat`, `aider_repomap_style`, `adco_v1_1`, `adco_v1_2_1`) -> `FROZEN_PHASE_4_SYSTEM_PROMPT` (`providers.py`) -> `ModelProviderInterface.generate()` (`providers.py`) -> `extract_unified_diff()` (`agent.py`) -> `validate_unified_diff()` (`patch_validator.py`) -> `SubprocessDockerRunner.validate_patch()` (`docker_runner.py`, applying model patch + `swebench_test_patches.json` in fresh container with conda `testbed`) -> `LiveEvalResultStore.append_record()` (`store.py`, atomic JSONL + per-attempt artifact files).

## Audit Findings & Mitigations
1. **Patch validation gap** -> Mitigated by new `patch_validator.py` (detects empty, malformed, truncated, path-traversal, and duplicate-file diffs without silent repair).
2. **Docker image preflight gap** -> Mitigated by `check_image_available()` & `verify_required_images()` in `docker_runner.py`.
3. **Resume silent-retry risk on `TIMED_OUT`** -> Mitigated by explicit `ResumePolicy` enum (`SKIP_COMPLETED_ONLY`, `SKIP_ALL_ATTEMPTED`, `SKIP_TERMINAL_NON_INFRA`) in `store.py`.
4. **Raw unified-diff interface**: Retained intact as frozen Spec 37 default; any future structured JSON edit adapter would require a documented protocol amendment.
