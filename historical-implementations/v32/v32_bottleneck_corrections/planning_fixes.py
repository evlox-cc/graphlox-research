"""RC-05 Fixes: Safe Production-Only Plan Filtering & Fallback Completeness Guard (`planning_fixes.py`).

Addresses two confirmed planning defects observed in the Claude Sonnet 5.6 evaluation:
1. Test files (`tests/...`) placed inside `affected_files` caused the model to modify test files
   (colliding with SWE-bench's held-out `test_patch` on `scikit-learn__scikit-learn-10297`).
   `filter_production_affected_files()` separates production files from `targeted_tests`.
2. When `plan_parse_ok == False` (JSON truncated by adaptive thinking), `v3.1` fell back to
   a heuristic 2-file list (`related_descriptors.py`, `query.py` on `django__django-16256`) and
   still enforced multi-file completeness against that heuristic fallback, causing 2 wasted retries
   demanding an edit to `query.py` even though Claude had already fixed both true gold files.
   `should_enforce_multifile_completeness()` enforces completeness ONLY on parsed, source-verified plans!
"""

from __future__ import annotations

from graphlox.product.v32_bottleneck_corrections.patch_safety_policy import is_test_file_path


def filter_production_affected_files(
    planned_files: list[str],
    existing_targeted_tests: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Split planned files into `(production_affected_files, merged_targeted_tests)`."""
    prod: list[str] = []
    tests: list[str] = list(existing_targeted_tests or [])
    for fp in planned_files:
        clean = fp.strip()
        if not clean:
            continue
        if is_test_file_path(clean):
            if clean not in tests:
                tests.append(clean)
        else:
            if clean not in prod:
                prod.append(clean)
    return prod, tests


def should_enforce_multifile_completeness(
    *,
    plan_parse_ok: bool,
    verified_production_files: list[str],
) -> bool:
    """Enforce multi-file completeness ONLY when the model's structured plan parsed cleanly
    and names >= 2 verified production files (never against heuristic fallback file lists!)."""
    return bool(plan_parse_ok and len(verified_production_files) >= 2)
