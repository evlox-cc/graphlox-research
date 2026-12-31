"""Step 5: Pre-Official Validation Engine (`validation_engine.py`).

CRITICAL RESEARCH INTEGRITY GUARANTEE (ZERO HELD-OUT LEAKAGE):
Runs ONLY:
1. Strict unified-diff validation (`validate_unified_diff_v29`).
2. Isolated git worktree application (`git apply --check` + `git apply`).
3. Python `ast.parse()` syntax check on EVERY modified `.py` file.
4. Optional **existing base-repo tests ONLY** inside Docker (NEVER applies the held-out
   SWE-bench `test_patch` during validation or revision!).
"""

from __future__ import annotations

import ast
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.product.v29_debug import validate_unified_diff_v29


@dataclass(frozen=True, slots=True)
class PreOfficialValidationResult:
    patch_valid: bool
    patch_applied: bool
    syntax_ok: bool
    existing_tests_executed: bool
    existing_tests_passed: bool
    modified_files: tuple[str, ...]
    errors: tuple[str, ...]
    test_output_tail: str
    elapsed_s: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "patch_valid": self.patch_valid,
            "patch_applied": self.patch_applied,
            "syntax_ok": self.syntax_ok,
            "existing_tests_executed": self.existing_tests_executed,
            "existing_tests_passed": self.existing_tests_passed,
            "modified_files": list(self.modified_files),
            "errors": list(self.errors),
            "test_output_tail": self.test_output_tail[-1500:],
            "elapsed_s": round(self.elapsed_s, 2),
        }


def _build_base_test_command(repo_id: str, test_command: str) -> str:
    cmd = test_command.strip()
    if repo_id == "django/django":
        parts = cmd.split()
        norm = [
            p[len("tests/") : -len(".py")].replace("/", ".") if (p.startswith("tests/") and p.endswith(".py")) else p
            for p in parts
        ]
        return f"/opt/miniconda3/envs/testbed/bin/python {' '.join(norm).lstrip('./')}"
    if cmd.startswith("pytest"):
        return f"/opt/miniconda3/envs/testbed/bin/pytest {cmd[len('pytest'):].strip()}"
    if cmd.startswith("python"):
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd[len('python'):].strip()}"
    if cmd.startswith("bin/test"):
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd}"
    return f"export PATH=/opt/miniconda3/envs/testbed/bin:$PATH; {cmd}"


class ValidationEngine:
    """Pre-official validation engine (worktree apply + AST syntax + existing base tests ONLY)."""

    def validate(
        self,
        *,
        snapshot_path: Path | str,
        patch_text: str,
        repo_id: str = "",
        docker_image: str | None = None,
        base_test_command: str | None = None,
        run_existing_docker_tests: bool = True,
        timeout_s: int = 180,
    ) -> PreOfficialValidationResult:
        t0 = time.perf_counter()
        vres = validate_unified_diff_v29(patch_text)
        if not vres.valid:
            return PreOfficialValidationResult(
                patch_valid=False, patch_applied=False, syntax_ok=False,
                existing_tests_executed=False, existing_tests_passed=False,
                modified_files=(), errors=vres.errors, test_output_tail="",
                elapsed_s=time.perf_counter() - t0,
            )

        snap = Path(snapshot_path).resolve()
        errors: list[str] = []
        mod_files: list[str] = []
        syntax_ok = False
        applied = False

        with tempfile.TemporaryDirectory(prefix="glox_v30_val_") as td:
            wt = Path(td) / "wt"
            try:
                subprocess.run(
                    ["git", "-C", str(snap), "worktree", "add", "--detach", str(wt), "HEAD"],
                    check=True, capture_output=True, text=True, timeout=30,
                )
                chk = subprocess.run(
                    ["git", "-C", str(wt), "apply", "--check", "-"],
                    input=patch_text, capture_output=True, text=True, timeout=30,
                )
                if chk.returncode != 0:
                    errors.append(f"git apply --check failed: {(chk.stderr or chk.stdout).strip()[:300]}")
                    return PreOfficialValidationResult(
                        patch_valid=True, patch_applied=False, syntax_ok=False,
                        existing_tests_executed=False, existing_tests_passed=False,
                        modified_files=(), errors=tuple(errors), test_output_tail="",
                        elapsed_s=time.perf_counter() - t0,
                    )
                app = subprocess.run(
                    ["git", "-C", str(wt), "apply", "-"],
                    input=patch_text, capture_output=True, text=True, timeout=30,
                )
                st = subprocess.run(
                    ["git", "-C", str(wt), "status", "--porcelain"],
                    capture_output=True, text=True, timeout=30,
                )
                mod_files = [ln[3:].strip() for ln in st.stdout.splitlines() if ln.strip()]
                applied = (app.returncode == 0 and len(mod_files) > 0)
                if not applied:
                    errors.append(f"git apply failed: {(app.stderr or app.stdout).strip()[:300]}")
                    return PreOfficialValidationResult(
                        patch_valid=True, patch_applied=False, syntax_ok=False,
                        existing_tests_executed=False, existing_tests_passed=False,
                        modified_files=(), errors=tuple(errors), test_output_tail="",
                        elapsed_s=time.perf_counter() - t0,
                    )

                # AST syntax check on every modified Python file
                syntax_ok = True
                for mf in mod_files:
                    fp = wt / mf
                    if fp.suffix == ".py" and fp.is_file():
                        try:
                            ast.parse(fp.read_text(encoding="utf-8", errors="replace"), filename=mf)
                        except SyntaxError as exc:
                            syntax_ok = False
                            errors.append(f"SyntaxError in {mf} line {exc.lineno}: {exc.msg}")
            finally:
                subprocess.run(
                    ["git", "-C", str(snap), "worktree", "remove", "--force", str(wt)],
                    check=False, capture_output=True, text=True, timeout=30,
                )

        if not syntax_ok:
            return PreOfficialValidationResult(
                patch_valid=True, patch_applied=True, syntax_ok=False,
                existing_tests_executed=False, existing_tests_passed=False,
                modified_files=tuple(mod_files), errors=tuple(errors), test_output_tail="",
                elapsed_s=time.perf_counter() - t0,
            )

        # Optional existing base-repo tests inside Docker (STRICTLY WITHOUT held-out test_patch!)
        if not (run_existing_docker_tests and docker_image and base_test_command):
            return PreOfficialValidationResult(
                patch_valid=True, patch_applied=True, syntax_ok=True,
                existing_tests_executed=False, existing_tests_passed=False,
                modified_files=tuple(mod_files), errors=(), test_output_tail="",
                elapsed_s=time.perf_counter() - t0,
            )

        run_cmd = _build_base_test_command(repo_id, base_test_command)
        with tempfile.TemporaryDirectory(prefix="glox_v30_dkr_") as td:
            (Path(td) / "model.patch").write_text(patch_text, encoding="utf-8")
            # NOTE: Applies ONLY model.patch — NEVER official held-out test_patch!
            shell = f"set -e; cd /testbed; git apply /tmp/p/model.patch; {run_cmd}"
            try:
                proc = subprocess.run(
                    ["docker", "run", "--rm", "-v", f"{td}:/tmp/p:ro", docker_image, "bash", "-lc", shell],
                    capture_output=True, text=True, timeout=timeout_s,
                )
                combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
                passed = (proc.returncode == 0)
                if not passed:
                    errors.append(f"Existing base tests failed (exit={proc.returncode})")
                return PreOfficialValidationResult(
                    patch_valid=True, patch_applied=True, syntax_ok=True,
                    existing_tests_executed=True, existing_tests_passed=passed,
                    modified_files=tuple(mod_files), errors=tuple(errors),
                    test_output_tail=combined[-2000:],
                    elapsed_s=time.perf_counter() - t0,
                )
            except subprocess.TimeoutExpired:
                return PreOfficialValidationResult(
                    patch_valid=True, patch_applied=True, syntax_ok=True,
                    existing_tests_executed=True, existing_tests_passed=False,
                    modified_files=tuple(mod_files),
                    errors=(f"Existing base test timeout after {timeout_s}s",),
                    test_output_tail="",
                    elapsed_s=time.perf_counter() - t0,
                )
