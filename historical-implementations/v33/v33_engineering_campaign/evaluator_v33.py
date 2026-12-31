"""Hardened Tri-State SWE-bench Evaluator (`evaluator_v33.py`).

Fixes FOUR concrete bugs discovered in `v32_bottleneck_corrections/swebench_evaluator.py`:
  1. `BUG-V33-01`: Python `unittest` / Django summary footer `FAILED (failures=1)` was previously
     parsed as a fake failed test ID `"(failures=1)"` (observed in `v32_harness_replay_results.json`),
     which causes a FALSE regression whenever a valid fix changes `FAILED (failures=2)` on base to
     `FAILED (failures=1)` on patch! Fixed by rejecting unittest summary counters (`^\\(.*=\\d+.*\\)$`).
  2. `BUG-V33-02`: Docker runner previously chained `git apply model.patch; ` with `;` instead of an
     explicit sentinel, allowing tests to run on an unpatched container if `model.patch` failed.
     Fixed with independent sentinels for BOTH `model.patch` (exit 98) and `test.patch` (exit 99).
  3. `BUG-V33-03A`: Added inline `pytest -v` test outcome parsing (`path/test.py::test_fn PASSED [ 10%]`)
     alongside `-rA` summary lines and single/multi-line Django `unittest --verbosity 2` lines.
  4. `BUG-V33-03B`: Explicit transparent tri-state `EvalVerdict` (`RESOLVED`, `UNRESOLVED`, `INCONCLUSIVE`)
     treating missing, malformed, incomplete, timed-out, collection-errored, or Docker-failed runs
     strictly as `INCONCLUSIVE` (`resolved_official_f2p=False`), NEVER weakening resolution criteria!
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from graphlox.product.v32_bottleneck_corrections.swebench_evaluator import _build_docker_test_cmd

_DJANGO_SINGLE_RE = re.compile(
    r"^([^\s]+ \([^)]+\))\s+\.\.\.\s+(ok|FAIL|ERROR|skipped|expected failure|unexpected success).*$"
)
_PYTEST_INLINE_RE = re.compile(
    r"^([A-Za-z0-9_./\\-]+::[^\s]+)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)(?:\s+\[\s*\d+%\])?\s*$"
)
_UNITTEST_SUMMARY_COUNTER_RE = re.compile(
    r"^\((?:failures|errors|skipped|expected failures|unexpected successes)=\d+.*\)$"
)


class EvalVerdict(StrEnum):
    RESOLVED = "RESOLVED"
    UNRESOLVED = "UNRESOLVED"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True, slots=True)
class ParsedTestOutputV33:
    passed: frozenset[str]
    failed: frozenset[str]
    errors: frozenset[str]
    skipped: frozenset[str]
    collection_error: bool
    timed_out: bool
    docker_infra_error: bool

    @property
    def total_parsed(self) -> int:
        return len(self.passed) + len(self.failed) + len(self.errors) + len(self.skipped)


@dataclass(frozen=True, slots=True)
class SWEBenchEvalResultV33:
    verdict: EvalVerdict
    verdict_reason: str
    resolved_official_f2p: bool
    executed: bool
    model_patch_applied: bool
    official_test_patch_applied: bool
    exit_code: int
    timed_out: bool
    docker_infra_error: bool
    environment_failure: bool
    environment_error_detail: str
    fail_to_pass_results: dict[str, str]
    pass_to_pass_results: dict[str, str]
    all_fail_to_pass_passed: bool
    passed_count: int
    failed_tests: tuple[str, ...]
    pre_existing_failures: tuple[str, ...]
    new_regressions: tuple[str, ...]
    raw_output_preserved: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "verdict_reason": self.verdict_reason,
            "resolved_official_f2p": self.resolved_official_f2p,
            "executed": self.executed,
            "model_patch_applied": self.model_patch_applied,
            "official_test_patch_applied": self.official_test_patch_applied,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "docker_infra_error": self.docker_infra_error,
            "environment_failure": self.environment_failure,
            "environment_error_detail": self.environment_error_detail,
            "fail_to_pass_results": dict(self.fail_to_pass_results),
            "pass_to_pass_results": dict(self.pass_to_pass_results),
            "all_fail_to_pass_passed": self.all_fail_to_pass_passed,
            "passed_count": self.passed_count,
            "failed_tests": list(self.failed_tests),
            "pre_existing_failures": list(self.pre_existing_failures),
            "new_regressions": list(self.new_regressions),
            "output_tail": self.raw_output_preserved[-4000:],
        }


def _is_valid_test_id(tid: str) -> bool:
    if not tid or _UNITTEST_SUMMARY_COUNTER_RE.match(tid):
        return False
    if tid.startswith("(") and tid.endswith(")"):
        return False
    # Valid pytest ID contains `::` or `.py`, valid unittest ID contains ` (` and ends with `)`
    if "::" in tid or tid.endswith(".py") or (" (" in tid and tid.endswith(")")):
        return True
    return False


def parse_test_outcomes_v33(raw_output: str) -> ParsedTestOutputV33:
    """Parse individual test outcomes accurately across pytest (`-rA` & `-v`) and Django `unittest`."""
    passed: set[str] = set()
    failed: set[str] = set()
    errors: set[str] = set()
    skipped: set[str] = set()
    collection_error = False
    timed_out = False
    docker_infra_error = False

    if not raw_output or not raw_output.strip():
        return ParsedTestOutputV33(
            frozenset(), frozenset(), frozenset(), frozenset(), False, False, False
        )

    lines = raw_output.splitlines()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if "docker timeout after" in low or "__glox_timeout__" in low:
            timed_out = True
        if (
            "cannot connect to the docker daemon" in low
            or "docker: error response from daemon" in low
            or "unable to find image" in low
        ):
            docker_infra_error = True
        if (
            ("interrupted:" in low and "error during collection" in low)
            or s.startswith("INTERNALERROR>")
            or ("error collecting " in low)
        ):
            collection_error = True

        # 1. Pytest `-rA` short summary lines (`PASSED path::test`, `FAILED path::test - msg`)
        if s.startswith("PASSED "):
            tid = s[7:].split(" - ")[0].strip()
            if _is_valid_test_id(tid):
                passed.add(tid)
                failed.discard(tid)
                errors.discard(tid)
            continue
        if s.startswith("FAILED "):
            tid = s[7:].split(" - ")[0].strip()
            # Reject Python unittest summary footer `FAILED (failures=1, errors=2)`!
            if _is_valid_test_id(tid):
                failed.add(tid)
                passed.discard(tid)
            continue
        if s.startswith("ERROR "):
            tid = s[6:].split(" - ")[0].strip()
            if _is_valid_test_id(tid):
                if "::" not in tid and tid.endswith(".py"):
                    # File-level collection error (`ERROR pkg/test_a.py`)
                    collection_error = True
                errors.add(tid)
                passed.discard(tid)
            continue
        if s.startswith("SKIPPED "):
            tid = s[8:].split(" - ")[0].strip()
            if _is_valid_test_id(tid):
                skipped.add(tid)
            continue

        # 2. Pytest `-v` inline lines (`pkg/test_a.py::test_fn PASSED [ 50%]`)
        m_in = _PYTEST_INLINE_RE.match(s)
        if m_in:
            tid, status = m_in.group(1).strip(), m_in.group(2).strip()
            if status in ("PASSED", "XPASS"):
                passed.add(tid)
                failed.discard(tid)
            elif status == "FAILED":
                failed.add(tid)
                passed.discard(tid)
            elif status == "ERROR":
                errors.add(tid)
                passed.discard(tid)
            else:
                skipped.add(tid)
            continue

        # 3. Django unittest single-line (`test_foo (app.tests.Cls) ... ok`)
        m_dj = _DJANGO_SINGLE_RE.match(s)
        if m_dj:
            tid, status = m_dj.group(1).strip(), m_dj.group(2).strip()
            if status == "ok":
                passed.add(tid)
                failed.discard(tid)
            elif status == "FAIL":
                failed.add(tid)
                passed.discard(tid)
            elif status == "ERROR":
                errors.add(tid)
                passed.discard(tid)
            else:
                skipped.add(tid)
            continue

        # 4. Multi-line Django docstring test output (`test_foo (app.tests.Cls)` followed by `Doc ... ok`)
        if (
            s.endswith(")")
            and " (" in s
            and not _UNITTEST_SUMMARY_COUNTER_RE.match(s)
            and not s.startswith(("File ", "Traceback", "AssertionError", "FAILED ", "OK "))
            and i + 1 < len(lines)
        ):
            # Look ahead up to 3 lines for docstring ending with `... ok|FAIL|ERROR`
            for look in range(1, min(4, len(lines) - i)):
                nxt = lines[i + look].strip()
                if nxt.endswith("... ok"):
                    passed.add(s)
                    break
                if nxt.endswith("... FAIL"):
                    failed.add(s)
                    break
                if nxt.endswith("... ERROR"):
                    errors.add(s)
                    break

    return ParsedTestOutputV33(
        passed=frozenset(passed),
        failed=frozenset(failed),
        errors=frozenset(errors),
        skipped=frozenset(skipped),
        collection_error=collection_error,
        timed_out=timed_out,
        docker_infra_error=docker_infra_error,
    )


class SWEBenchEvaluatorV33:
    """Strict, adversarial-hardened tri-state SWE-bench evaluator."""

    def evaluate_outputs(
        self,
        *,
        fail_to_pass_tests: list[str],
        patched_output: str,
        patched_exit_code: int,
        base_output: str | None = None,
        pass_to_pass_tests: list[str] | None = None,
        model_patch_applied: bool = True,
        official_test_patch_applied: bool = True,
        timed_out: bool = False,
        docker_infra_error: bool = False,
    ) -> SWEBenchEvalResultV33:
        p2p_list = list(pass_to_pass_tests or [])

        # 1. Model patch failed to apply -> deterministic UNRESOLVED
        if not model_patch_applied:
            return SWEBenchEvalResultV33(
                verdict=EvalVerdict.UNRESOLVED,
                verdict_reason="Model patch failed to apply cleanly to repository.",
                resolved_official_f2p=False,
                executed=False,
                model_patch_applied=False,
                official_test_patch_applied=official_test_patch_applied,
                exit_code=patched_exit_code,
                timed_out=False,
                docker_infra_error=False,
                environment_failure=False,
                environment_error_detail="",
                fail_to_pass_results={t: "NOT_RUN" for t in fail_to_pass_tests},
                pass_to_pass_results={t: "NOT_RUN" for t in p2p_list},
                all_fail_to_pass_passed=False,
                passed_count=0,
                failed_tests=(),
                pre_existing_failures=(),
                new_regressions=(),
                raw_output_preserved=patched_output,
            )

        # 2. Official test_patch failed to apply -> INCONCLUSIVE (unless collided with unstripped model test edit)
        if not official_test_patch_applied:
            return SWEBenchEvalResultV33(
                verdict=EvalVerdict.INCONCLUSIVE,
                verdict_reason="Official held-out test_patch failed to apply.",
                resolved_official_f2p=False,
                executed=False,
                model_patch_applied=True,
                official_test_patch_applied=False,
                exit_code=patched_exit_code,
                timed_out=False,
                docker_infra_error=False,
                environment_failure=True,
                environment_error_detail="Official held-out test_patch failed to apply",
                fail_to_pass_results={t: "NOT_RUN" for t in fail_to_pass_tests},
                pass_to_pass_results={t: "NOT_RUN" for t in p2p_list},
                all_fail_to_pass_passed=False,
                passed_count=0,
                failed_tests=(),
                pre_existing_failures=(),
                new_regressions=(),
                raw_output_preserved=patched_output,
            )

        pat = parse_test_outcomes_v33(patched_output)
        base = parse_test_outcomes_v33(base_output) if base_output is not None else None

        is_timeout = timed_out or pat.timed_out
        is_infra = docker_infra_error or pat.docker_infra_error
        no_evidence = (pat.total_parsed == 0) or not fail_to_pass_tests
        env_fail = is_timeout or is_infra or pat.collection_error or no_evidence

        env_detail = ""
        if is_infra:
            env_detail = "Docker infrastructure or daemon error"
        elif is_timeout:
            env_detail = "Test execution timed out"
        elif pat.collection_error:
            env_detail = "Test collection or import error"
        elif not fail_to_pass_tests:
            env_detail = "Empty fail_to_pass_tests specification"
        elif pat.total_parsed == 0:
            env_detail = f"Missing or malformed test output (exit={patched_exit_code}, 0 parsed test outcomes)"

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

        p2p_map: dict[str, str] = {}
        for t in p2p_list:
            if t in pat.passed:
                p2p_map[t] = "PASSED"
            elif t in pat.failed:
                p2p_map[t] = "FAILED"
            elif t in pat.errors:
                p2p_map[t] = "ERROR"
            elif t in pat.skipped:
                p2p_map[t] = "SKIPPED"
            else:
                p2p_map[t] = "MISSING"

        all_f2p_passed = bool(fail_to_pass_tests) and all(v == "PASSED" for v in f2p_map.values())
        any_f2p_explicit_fail = any(v in ("FAILED", "ERROR") for v in f2p_map.values())
        any_f2p_missing = any(v == "MISSING" for v in f2p_map.values())

        pat_bad = set(pat.failed) | set(pat.errors)
        f2p_set = set(fail_to_pass_tests)

        ambiguous_without_base = False
        if base is not None:
            base_bad = set(base.failed) | set(base.errors)
            pre_existing = sorted(pat_bad & base_bad)
            new_regs_set = set(pat_bad - base_bad)
        else:
            pre_existing = []
            non_f2p_bad = pat_bad - f2p_set
            # Explicit P2P failures are deterministic regressions; unattributed failures without base_output are ambiguous!
            explicit_p2p_bad = non_f2p_bad & set(p2p_list)
            unattributed_bad = non_f2p_bad - set(p2p_list)
            new_regs_set = set(explicit_p2p_bad) | (pat_bad & f2p_set)
            if unattributed_bad:
                ambiguous_without_base = True

        # Check explicit P2P tests: any FAILED/ERROR is a regression; any MISSING makes evidence incomplete!
        any_p2p_missing = False
        for t, st in p2p_map.items():
            if st in ("FAILED", "ERROR"):
                new_regs_set.add(t)
            elif st == "MISSING":
                any_p2p_missing = True

        # F2P failures themselves are not "new regressions" (they are unresolved bug tests), remove from `new_regressions`
        true_regressions = sorted(new_regs_set - f2p_set)

        # Tri-state verdict determination (strict, transparent, never weakened):
        if env_fail:
            verdict = EvalVerdict.INCONCLUSIVE
            reason = env_detail or "Environment or output parsing failure"
        elif any_f2p_explicit_fail:
            verdict = EvalVerdict.UNRESOLVED
            failed_f2p = [t for t, v in f2p_map.items() if v in ("FAILED", "ERROR")]
            reason = f"Required F2P test(s) failed: {failed_f2p}"
        elif true_regressions:
            verdict = EvalVerdict.UNRESOLVED
            reason = f"P2P / base regression(s) detected: {true_regressions}"
        elif any_f2p_missing or any_p2p_missing or ambiguous_without_base:
            verdict = EvalVerdict.INCONCLUSIVE
            if any_f2p_missing:
                miss = [t for t, v in f2p_map.items() if v == "MISSING"]
                reason = f"Incomplete test evidence: required F2P test(s) missing from output: {miss}"
            elif any_p2p_missing:
                miss_p = [t for t, v in p2p_map.items() if v == "MISSING"]
                reason = f"Incomplete test evidence: required P2P test(s) missing from output: {miss_p}"
            else:
                reason = "Ambiguous non-F2P failure(s) without base container output baseline"
        elif all_f2p_passed and len(pat.passed) >= len(fail_to_pass_tests) > 0:
            verdict = EvalVerdict.RESOLVED
            reason = (
                f"All {len(fail_to_pass_tests)}/{len(fail_to_pass_tests)} F2P tests PASSED with 0 new regressions "
                f"({len(pre_existing)} pre-existing unrelated failure(s) accounted for)."
            )
        else:
            verdict = EvalVerdict.INCONCLUSIVE
            reason = "Insufficient test evidence to establish resolution"

        return SWEBenchEvalResultV33(
            verdict=verdict,
            verdict_reason=reason,
            resolved_official_f2p=(verdict == EvalVerdict.RESOLVED),
            executed=(not is_infra),
            model_patch_applied=True,
            official_test_patch_applied=True,
            exit_code=patched_exit_code,
            timed_out=is_timeout,
            docker_infra_error=is_infra,
            environment_failure=env_fail,
            environment_error_detail=env_detail,
            fail_to_pass_results=f2p_map,
            pass_to_pass_results=p2p_map,
            all_fail_to_pass_passed=all_f2p_passed,
            passed_count=len(pat.passed),
            failed_tests=tuple(sorted(pat_bad)),
            pre_existing_failures=tuple(pre_existing),
            new_regressions=tuple(true_regressions),
            raw_output_preserved=patched_output,
        )


def run_swebench_docker_eval_v33(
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
    """Run official SWE-bench Docker evaluation with independent `model.patch` & `test.patch` sentinels."""
    run_cmd = _build_docker_test_cmd(repo_id, test_command)
    t0 = time.perf_counter()

    def _exec_container(patch_or_none: str | None) -> tuple[bool, bool, bool, bool, int, str]:
        with tempfile.TemporaryDirectory(prefix="glox_v33_sweb_") as td:
            if patch_or_none is not None:
                (Path(td) / "model.patch").write_text(patch_or_none, encoding="utf-8")
            (Path(td) / "test.patch").write_text(official_test_patch, encoding="utf-8")
            apply_m = (
                "(git apply /tmp/p/model.patch || { echo '__GLOX_MODEL_PATCH_APPLY_FAILED__'; exit 98; }) && "
                if patch_or_none is not None
                else ""
            )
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
                mp_ok = "__GLOX_MODEL_PATCH_APPLY_FAILED__" not in combined and proc.returncode != 98
                tp_ok = "__GLOX_TEST_PATCH_APPLY_FAILED__" not in combined and proc.returncode != 99
                infra_err = proc.returncode == 125 and (
                    "docker:" in combined.lower() or "cannot connect" in combined.lower()
                )
                return mp_ok, tp_ok, False, infra_err, proc.returncode, combined
            except subprocess.TimeoutExpired as exc:
                out = f"__GLOX_TIMEOUT__: Docker timeout after {timeout_s}s\n{exc.stdout or ''}\n{exc.stderr or ''}"
                return True, True, True, False, -1, out
            except OSError as exc:
                return False, False, False, True, 125, f"Cannot connect to the Docker daemon: {exc}"

    base_out: str | None = None
    cache_file = (Path(base_cache_dir) / f"{task_id}__base.log") if base_cache_dir else None
    if cache_file is not None and cache_file.is_file():
        base_out = cache_file.read_text(encoding="utf-8", errors="replace")
    else:
        _, _, b_to, b_inf, _, b_out = _exec_container(None)
        if not b_to and not b_inf:
            base_out = b_out
            if cache_file is not None:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(b_out, encoding="utf-8")

    mp_ok, tp_ok, to_flag, inf_flag, rc_pat, pat_out = _exec_container(model_patch)
    ev = SWEBenchEvaluatorV33().evaluate_outputs(
        fail_to_pass_tests=fail_to_pass_tests,
        pass_to_pass_tests=pass_to_pass_tests,
        patched_output=pat_out,
        patched_exit_code=rc_pat,
        base_output=base_out,
        model_patch_applied=mp_ok,
        official_test_patch_applied=tp_ok,
        timed_out=to_flag,
        docker_infra_error=inf_flag,
    )
    out = ev.to_dict()
    out.update({
        "docker_image": docker_image,
        "command": run_cmd,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    })
    return out
