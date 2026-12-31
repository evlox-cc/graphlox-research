"""RC-01 Fix: Versioned Per-Test SWE-bench Evaluator (`swebench_evaluator.py`).

Fixes the verified evaluation-harness flaw in `openrouter_campaign_runner.py` (which checked
only global `proc.returncode == 0` and ignored `fail_to_pass_tests`):
- Parses individual test outcomes for BOTH `pytest -rA` and Django `unittest --verbosity 2`.
- Separately records:
    * `fail_to_pass_results` (exact status per required F2P test)
    * `new_regressions` (tests that passed on base or pass_to_pass but FAILED after model patch)
    * `pre_existing_failures` (tests already failing on unmodified base container)
    * `environment_failure` (collection/import/patch-apply/timeout failures)
    * raw `exit_code` and `output_tail`
- Strict resolution rule (NEVER weakened):
    `resolved_official_f2p == True` IF AND ONLY IF:
      1. `official_test_patch_applied == True` AND `not environment_failure`, AND
      2. **100% of required `fail_to_pass_tests` explicitly report `PASSED`**, AND
      3. **`len(new_regressions) == 0`** (zero regressions relative to base-repo test outcomes!).
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_DJANGO_TEST_RE = re.compile(r"^([^\s]+ \([^)]+\))\s+\.\.\.\s+(ok|FAIL|ERROR|skipped|expected failure|unexpected success).*$")


@dataclass(frozen=True, slots=True)
class ParsedTestOutput:
    passed: frozenset[str]
    failed: frozenset[str]
    errors: frozenset[str]
    skipped: frozenset[str]
    collection_error: bool


@dataclass(frozen=True, slots=True)
class SWEBenchEvalResult:
    executed: bool
    official_test_patch_applied: bool
    exit_code: int
    environment_failure: bool
    environment_error_detail: str
    fail_to_pass_results: dict[str, str]
    all_fail_to_pass_passed: bool
    passed_count: int
    failed_tests: tuple[str, ...]
    pre_existing_failures: tuple[str, ...]
    new_regressions: tuple[str, ...]
    resolved_official_f2p: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "executed": self.executed,
            "official_test_patch_applied": self.official_test_patch_applied,
            "exit_code": self.exit_code,
            "environment_failure": self.environment_failure,
            "environment_error_detail": self.environment_error_detail,
            "fail_to_pass_results": dict(self.fail_to_pass_results),
            "all_fail_to_pass_passed": self.all_fail_to_pass_passed,
            "passed_count": self.passed_count,
            "failed_tests": list(self.failed_tests),
            "pre_existing_failures": list(self.pre_existing_failures),
            "new_regressions": list(self.new_regressions),
            "resolved_official_f2p": self.resolved_official_f2p,
        }


def parse_test_outcomes(raw_output: str) -> ParsedTestOutput:
    """Parse individual test outcomes from pytest (`-rA` / `-v`) and Django unittest (`--verbosity 2`)."""
    passed: set[str] = set()
    failed: set[str] = set()
    errors: set[str] = set()
    skipped: set[str] = set()
    collection_error = False

    lines = raw_output.splitlines()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        if "Interrupted:" in s and "error during collection" in s:
            collection_error = True
        if s.startswith("error: patch failed:") or s.startswith("error: ") and "patch does not apply" in s:
            collection_error = True

        # Pytest `-rA` short test summary / verbose lines
        if s.startswith("PASSED "):
            tid = s[7:].split(" - ")[0].strip()
            if tid:
                passed.add(tid)
                failed.discard(tid)
            continue
        if s.startswith("FAILED "):
            tid = s[7:].split(" - ")[0].strip()
            if tid:
                failed.add(tid)
                passed.discard(tid)
            continue
        if s.startswith("ERROR "):
            tid = s[6:].split(" - ")[0].strip()
            if tid:
                errors.add(tid)
                passed.discard(tid)
            continue
        if s.startswith("SKIPPED "):
            skipped.add(s[8:].strip())
            continue

        # Django unittest `--verbosity 2` lines: `test_foo (pkg.mod.Cls) ... ok`
        m = _DJANGO_TEST_RE.match(s)
        if m:
            tid, status = m.group(1).strip(), m.group(2).strip()
            if status == "ok":
                passed.add(tid)
            elif status == "FAIL":
                failed.add(tid)
            elif status == "ERROR":
                errors.add(tid)
            else:
                skipped.add(tid)
            continue

        # Multi-line Django docstring test output (`test_foo (cls)` on line i, `... ok` on line i+1)
        if s.endswith(")") and " (" in s and not s.startswith(("File ", "Traceback", "AssertionError")) and i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if nxt.endswith("... ok"):
                passed.add(s)
            elif nxt.endswith("... FAIL"):
                failed.add(s)
            elif nxt.endswith("... ERROR"):
                errors.add(s)

    return ParsedTestOutput(
        passed=frozenset(passed),
        failed=frozenset(failed),
        errors=frozenset(errors),
        skipped=frozenset(skipped),
        collection_error=collection_error,
    )


class SWEBenchTestEvaluator:
    """Strict, regression-aware per-test evaluator for SWE-bench Verified tasks."""

    def evaluate_outputs(
        self,
        *,
        fail_to_pass_tests: list[str],
        patched_output: str,
        patched_exit_code: int,
        base_output: str | None = None,
        pass_to_pass_tests: list[str] | None = None,
        official_test_patch_applied: bool = True,
    ) -> SWEBenchEvalResult:
        """Evaluate patched test run against exact `fail_to_pass_tests`, optional `pass_to_pass_tests`,
        and optional base-repo baseline."""
        if not official_test_patch_applied:
            return SWEBenchEvalResult(
                executed=False,
                official_test_patch_applied=False,
                exit_code=patched_exit_code,
                environment_failure=True,
                environment_error_detail="Official held-out test_patch failed to apply",
                fail_to_pass_results={t: "NOT_RUN" for t in fail_to_pass_tests},
                all_fail_to_pass_passed=False,
                passed_count=0,
                failed_tests=(),
                pre_existing_failures=(),
                new_regressions=(),
                resolved_official_f2p=False,
            )

        pat = parse_test_outcomes(patched_output)
        base = parse_test_outcomes(base_output) if base_output is not None else None

        # Detect environment / collection / syntax failures
        env_fail = pat.collection_error or (
            patched_exit_code != 0 and len(pat.passed) == 0 and len(pat.failed) == 0
        )
        env_detail = ""
        if pat.collection_error:
            env_detail = "Test collection or patch application error"
        elif env_fail:
            env_detail = f"Non-zero exit ({patched_exit_code}) with zero parsed test outcomes"

        # Evaluate EVERY required fail_to_pass test explicitly
        f2p_map: dict[str, str] = {}
        for t in fail_to_pass_tests:
            if t in pat.passed:
                f2p_map[t] = "PASSED"
            elif t in pat.failed:
                f2p_map[t] = "FAILED"
            elif t in pat.errors:
                f2p_map[t] = "ERROR"
            else:
                f2p_map[t] = "MISSING"

        all_f2p_ok = bool(fail_to_pass_tests) and all(v == "PASSED" for v in f2p_map.values())

        pat_bad = set(pat.failed) | set(pat.errors)
        if base is not None:
            base_bad = set(base.failed) | set(base.errors)
            pre_existing = sorted(pat_bad & base_bad)
            # Any failure in patched run that did NOT already fail on unmodified base is a genuine regression!
            new_regs_set = set(pat_bad - base_bad)
        else:
            # Conservative fail-closed default when no base baseline is provided: treat ALL bad tests as regressions!
            pre_existing = []
            new_regs_set = set(pat_bad)

        # Also check explicit pass_to_pass_tests if provided: any failed/errored P2P test is ALWAYS a regression!
        if pass_to_pass_tests:
            for p2p in pass_to_pass_tests:
                if p2p in pat_bad:
                    new_regs_set.add(p2p)

        new_regs = sorted(new_regs_set)

        resolved = (
            official_test_patch_applied
            and not env_fail
            and all_f2p_ok
            and len(new_regs) == 0
        )
        return SWEBenchEvalResult(
            executed=True,
            official_test_patch_applied=True,
            exit_code=patched_exit_code,
            environment_failure=env_fail,
            environment_error_detail=env_detail,
            fail_to_pass_results=f2p_map,
            all_fail_to_pass_passed=all_f2p_ok,
            passed_count=len(pat.passed),
            failed_tests=tuple(sorted(pat_bad)),
            pre_existing_failures=tuple(pre_existing),
            new_regressions=tuple(new_regs),
            resolved_official_f2p=resolved,
        )


def _build_docker_test_cmd(repo_id: str, test_command: str) -> str:
    cmd = test_command.strip()
    if repo_id == "django/django":
        parts = cmd.split()
        norm = [
            p[len("tests/") : -len(".py")].replace("/", ".")
            if (p.startswith("tests/") and p.endswith(".py"))
            else p
            for p in parts
        ]
        return f"/opt/miniconda3/envs/testbed/bin/python {' '.join(norm).lstrip('./')}"
    if cmd.startswith("pytest"):
        return f"/opt/miniconda3/envs/testbed/bin/pytest {cmd[len('pytest') :].strip()}"
    if cmd.startswith("python"):
        return f"/opt/miniconda3/envs/testbed/bin/python {cmd[len('python') :].strip()}"
    return f"export PATH=/opt/miniconda3/envs/testbed/bin:$PATH; {cmd}"


def run_swebench_docker_eval_v32(
    *,
    task_id: str,
    repo_id: str,
    docker_image: str,
    model_patch: str,
    official_test_patch: str,
    test_command: str,
    fail_to_pass_tests: list[str],
    pass_to_pass_tests: list[str] | None = None,
    base_cache_dir: Path | None = None,
    timeout_s: int = 240,
) -> dict[str, Any]:
    """Run official SWE-bench Docker evaluation with cached base baseline & per-test F2P/P2P verification."""
    run_cmd = _build_docker_test_cmd(repo_id, test_command)
    t0 = time.perf_counter()

    def _exec_container(patch_or_none: str | None) -> tuple[bool, int, str]:
        with tempfile.TemporaryDirectory(prefix="glox_v32_sweb_") as td:
            if patch_or_none is not None:
                (Path(td) / "model.patch").write_text(patch_or_none, encoding="utf-8")
            (Path(td) / "test.patch").write_text(official_test_patch, encoding="utf-8")
            apply_m = "git apply /tmp/p/model.patch; " if patch_or_none is not None else ""
            # Separate test_patch application check so we distinguish test_patch failure cleanly
            shell = (
                f"cd /testbed && {apply_m}"
                f"(git apply /tmp/p/test.patch || {{ echo '__GLOX_TEST_PATCH_APPLY_FAILED__'; exit 99; }}) && "
                f"{run_cmd}"
            )
            try:
                proc = subprocess.run(
                    ["docker", "run", "--rm", "-v", f"{td}:/tmp/p:ro", docker_image, "bash", "-lc", shell],
                    capture_output=True,
                    text=True,
                    timeout=timeout_s,
                )
                combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
                tp_ok = "__GLOX_TEST_PATCH_APPLY_FAILED__" not in combined and proc.returncode != 99
                return tp_ok, proc.returncode, combined
            except subprocess.TimeoutExpired as exc:
                return True, -1, f"Docker timeout after {timeout_s}s\n{exc.stderr or ''}"

    # 1. Load or compute unmodified base container baseline (cached per task_id for reproducibility!)
    base_out: str | None = None
    cache_file = (Path(base_cache_dir) / f"{task_id}__base.log") if base_cache_dir else None
    if cache_file is not None and cache_file.is_file():
        base_out = cache_file.read_text(encoding="utf-8", errors="replace")
    else:
        _, _, b_out = _exec_container(None)
        base_out = b_out
        if cache_file is not None:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(b_out, encoding="utf-8")

    # 2. Execute model_patch + untouched official test_patch
    tp_applied, rc_pat, pat_out = _exec_container(model_patch)
    ev = SWEBenchTestEvaluator().evaluate_outputs(
        fail_to_pass_tests=fail_to_pass_tests,
        pass_to_pass_tests=pass_to_pass_tests,
        patched_output=pat_out,
        patched_exit_code=rc_pat,
        base_output=base_out,
        official_test_patch_applied=tp_applied,
    )
    out = ev.to_dict()
    out.update({
        "docker_image": docker_image,
        "command": run_cmd,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "output_tail": pat_out[-4000:],
    })
    return out
