# Docker Execution Reliability Audit (Stage 5)

- **Verified Existing Guarantees (`src/graphlox/live_eval/docker_runner.py`)**:
  - Preflight daemon check (`check_docker()`).
  - Unique per-attempt `--name graphlox_eval_<hex>` + guaranteed `finally: _force_remove_container()` preventing orphaned containers.
  - Official `swebench_test_patches.json` loading, conda `testbed` activation, SymPy `bin/test` fallback, and strict exit-code separation (`99` model patch apply, `98` test_patch infra, `125/126/127` startup infra, other non-zero test failure).
- **New Hardening Added**:
  - `check_image_available(image)` and `verify_required_images(tasks)` using `docker image inspect` so missing local SWE-bench images are reported explicitly before execution starts.
- **Host Status**: Docker daemon is currently stopped (`unix:///Users/asifrec/.docker/run/docker.sock`); must be started before pilot execution. All mocked reliability tests pass.
