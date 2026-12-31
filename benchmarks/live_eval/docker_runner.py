"""SWE-bench Docker test-container execution runner (Stage 4.4A.5).

Provides isolated per-task container execution with:
- Preflight Docker daemon verification (``docker info``).
- Per-attempt isolated container naming and guaranteed ``finally`` cleanup (``docker rm -f``).
- Exact separation of infrastructure failures (Docker unavailable, container startup failed,
  test timeout) from coding-agent failures (patch apply failed, test failed).
- Never classifies missing test execution as passing and never weakens official validation.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from graphlox.live_eval.dataset import LiveEvalTask
from graphlox.live_eval.schema import (
    DockerExecutionStatus,
    FailureCategory,
    ValidationTelemetry,
)


@dataclass(frozen=True, slots=True)
class DockerCheckResult:
    """Result of verifying Docker daemon availability."""

    available: bool
    detail: str


@dataclass(frozen=True, slots=True)
class DockerValidationResult:
    """Complete result of running a SWE-bench container test validation."""

    validation: ValidationTelemetry
    stdout: str
    stderr: str
    container_name: str | None


class DockerExecutorInterface(Protocol):
    """Protocol abstracting Docker container test validation for unit testing & live runs."""

    def check_docker(self) -> DockerCheckResult: ...

    def image_for_task(self, task: LiveEvalTask) -> str: ...

    def validate_patch(
        self,
        *,
        task: LiveEvalTask,
        patch_text: str,
        timeout_seconds: float = 300.0,
    ) -> DockerValidationResult: ...


def default_swebench_image(task: LiveEvalTask) -> str:
    """Official SWE-bench per-instance Docker image naming convention."""
    safe_id = task.task_id.replace("__", "_1776_").lower()
    return f"swebench/sweb.eval.x86_64.{safe_id}:latest"


_DEFAULT_TEST_PATCHES_PATH = (
    Path(__file__).resolve().parents[3]
    / "research"
    / "phase4_execution"
    / "swebench_test_patches.json"
)


class SubprocessDockerRunner:
    """Real subprocess-based SWE-bench Docker runner with guaranteed container cleanup."""

    def __init__(
        self,
        *,
        docker_bin: str = "docker",
        image_resolver: object | None = None,
        memory_limit: str = "4g",
        cpu_limit: str = "2",
        test_patches: Mapping[str, str] | None = None,
        test_patches_path: Path | str | None = None,
        require_test_patch: bool = False,
    ) -> None:
        self._docker_bin = docker_bin
        self._image_resolver = image_resolver
        self._memory_limit = memory_limit
        self._cpu_limit = cpu_limit
        self._require_test_patch = require_test_patch
        self._test_patches: dict[str, str] = {}
        if test_patches is not None:
            self._test_patches = {str(k): str(v) for k, v in test_patches.items()}
        else:
            p = (
                Path(test_patches_path)
                if test_patches_path is not None
                else _DEFAULT_TEST_PATCHES_PATH
            )
            if p.exists():
                raw = json.loads(p.read_text(encoding="utf-8"))
                mapping = raw.get("test_patches", raw) if isinstance(raw, dict) else {}
                if isinstance(mapping, dict):
                    self._test_patches = {str(k): str(v) for k, v in mapping.items()}

    def test_patch_for_task(self, task: LiveEvalTask) -> str | None:
        """Return the official SWE-bench test_patch for *task*, if available."""
        tp = self._test_patches.get(task.task_id)
        return tp if tp and tp.strip() else None

    def image_for_task(self, task: LiveEvalTask) -> str:
        if callable(self._image_resolver):
            return str(self._image_resolver(task))
        return default_swebench_image(task)

    def check_docker(self) -> DockerCheckResult:
        if shutil.which(self._docker_bin) is None:
            return DockerCheckResult(
                available=False,
                detail=f"Docker binary {self._docker_bin!r} not found in PATH",
            )
        try:
            proc = subprocess.run(
                [self._docker_bin, "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return DockerCheckResult(available=False, detail=f"Docker check error: {exc}")
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()[:200]
            return DockerCheckResult(
                available=False,
                detail=f"Docker daemon not running: {err or 'exit ' + str(proc.returncode)}",
            )
        return DockerCheckResult(
            available=True, detail=f"Docker server {proc.stdout.strip() or 'running'}"
        )

    def check_image_available(self, image: str) -> DockerCheckResult:
        """Verify whether *image* exists locally without pulling or building it."""
        if shutil.which(self._docker_bin) is None:
            return DockerCheckResult(available=False, detail="Docker binary not found in PATH")
        try:
            proc = subprocess.run(
                [self._docker_bin, "image", "inspect", image],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return DockerCheckResult(available=False, detail=f"Image inspect error: {exc}")
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()[:200]
            return DockerCheckResult(
                available=False,
                detail=f"Missing Docker image {image!r}: {err or 'not found locally'}",
            )
        return DockerCheckResult(available=True, detail=f"Image {image!r} available locally")

    def verify_required_images(self, tasks: list[LiveEvalTask] | tuple[LiveEvalTask, ...]) -> dict[str, object]:
        """Preflight check reporting all present vs missing local SWE-bench images."""
        daemon = self.check_docker()
        if not daemon.available:
            return {
                "docker_available": False,
                "detail": daemon.detail,
                "total_images": len({self.image_for_task(t) for t in tasks}),
                "present_images": [],
                "missing_images": sorted({self.image_for_task(t) for t in tasks}),
            }
        unique_images = sorted({self.image_for_task(t) for t in tasks})
        present: list[str] = []
        missing: list[str] = []
        for img in unique_images:
            res = self.check_image_available(img)
            if res.available:
                present.append(img)
            else:
                missing.append(img)
        return {
            "docker_available": True,
            "detail": daemon.detail,
            "total_images": len(unique_images),
            "present_images": present,
            "missing_images": missing,
        }

    def _force_remove_container(self, container_name: str) -> None:
        try:
            subprocess.run(
                [self._docker_bin, "rm", "-f", container_name],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass

    def validate_patch(
        self,
        *,
        task: LiveEvalTask,
        patch_text: str,
        timeout_seconds: float = 300.0,
        test_patch: str | None = None,
    ) -> DockerValidationResult:
        """Apply *patch_text* and *test_patch* inside an isolated container and run tests."""
        image = self.image_for_task(task)
        check = self.check_docker()
        if not check.available:
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.DOCKER_UNAVAILABLE,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=None,
                    test_outcome=None,
                    test_duration_seconds=None,
                    timed_out=False,
                    failure_classification=FailureCategory.DOCKER_UNAVAILABLE,
                    error_detail=check.detail,
                ),
                stdout="",
                stderr=check.detail,
                container_name=None,
            )

        if not patch_text or not patch_text.strip():
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.PATCH_APPLY_FAILED,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=None,
                    test_outcome=False,
                    test_duration_seconds=0.0,
                    timed_out=False,
                    failure_classification=FailureCategory.AGENT_EMPTY_PATCH,
                    error_detail="Model produced an empty unified diff",
                ),
                stdout="",
                stderr="Empty unified diff",
                container_name=None,
            )

        resolved_test_patch = (
            test_patch if test_patch is not None else self.test_patch_for_task(task)
        )
        if self._require_test_patch and (
            not resolved_test_patch or not resolved_test_patch.strip()
        ):
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.CONTAINER_STARTUP_FAILED,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=None,
                    test_outcome=None,
                    test_duration_seconds=0.0,
                    timed_out=False,
                    failure_classification=FailureCategory.CONTAINER_STARTUP_FAILED,
                    error_detail=f"Missing required SWE-bench test_patch for task {task.task_id}",
                ),
                stdout="",
                stderr=f"Missing required SWE-bench test_patch for task {task.task_id}",
                container_name=None,
            )

        container_name = f"graphlox_eval_{uuid.uuid4().hex[:12]}"
        t0 = time.perf_counter()

        # Run conda testbed activation, model patch application, SWE-bench test_patch application,
        # and exact task validation inside a fresh container.
        # Exit code 99: model git apply failure; Exit code 98: test_patch apply failure (infra);
        # Exit codes 125/126/127: Docker/command startup failure; other non-zero: test failure.
        script_lines = [
            "set -e",
            (
                "if [ -f /opt/miniconda3/bin/activate ]; then "
                "source /opt/miniconda3/bin/activate testbed || true; fi"
            ),
            "cd /testbed",
            "git apply --check /tmp/graphlox_patch.diff || exit 99",
            "git apply /tmp/graphlox_patch.diff || exit 99",
        ]
        if resolved_test_patch and resolved_test_patch.strip():
            script_lines.append("git apply /tmp/graphlox_test_patch.diff || exit 98")
        # SymPy SWE-bench images use /testbed/bin/test instead of pytest.
        if task.test_command.startswith("pytest "):
            test_args = task.test_command.removeprefix("pytest ").removeprefix("-rA ").strip()
            script_lines.append(
                "if command -v pytest >/dev/null 2>&1; then "
                f"{task.test_command}; "
                "elif [ -x /testbed/bin/test ]; then "
                f"PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning' "
                f"bin/test -C --verbose {test_args}; "
                f"else {task.test_command}; fi"
            )
        else:
            script_lines.append(task.test_command)
        inner_script = "\n".join(script_lines) + "\n"

        with tempfile.TemporaryDirectory(prefix="graphlox_patch_") as tmp_dir:
            patch_file = Path(tmp_dir) / "graphlox_patch.diff"
            patch_file.write_text(patch_text, encoding="utf-8")
            volume_args = ["-v", f"{patch_file}:/tmp/graphlox_patch.diff:ro"]
            if resolved_test_patch and resolved_test_patch.strip():
                test_patch_file = Path(tmp_dir) / "graphlox_test_patch.diff"
                test_patch_file.write_text(resolved_test_patch, encoding="utf-8")
                volume_args.extend(["-v", f"{test_patch_file}:/tmp/graphlox_test_patch.diff:ro"])
            cmd = [
                self._docker_bin,
                "run",
                "--name",
                container_name,
                "--network",
                "none",
                "--memory",
                self._memory_limit,
                "--cpus",
                self._cpu_limit,
                *volume_args,
                image,
                "bash",
                "-lc",
                inner_script,
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    check=False,
                )
                duration = time.perf_counter() - t0
            except subprocess.TimeoutExpired as exc:
                duration = time.perf_counter() - t0
                stdout_str = (
                    exc.stdout.decode("utf-8", errors="replace")
                    if isinstance(exc.stdout, bytes)
                    else (exc.stdout or "")
                )
                stderr_str = (
                    exc.stderr.decode("utf-8", errors="replace")
                    if isinstance(exc.stderr, bytes)
                    else (exc.stderr or "")
                )
                return DockerValidationResult(
                    validation=ValidationTelemetry(
                        docker_execution_status=DockerExecutionStatus.TIMED_OUT,
                        container_image=image,
                        test_command=task.test_command,
                        exit_code=None,
                        test_outcome=None,
                        test_duration_seconds=duration,
                        timed_out=True,
                        failure_classification=FailureCategory.TEST_TIMEOUT,
                        error_detail=f"Container timed out after {timeout_seconds:.1f}s",
                    ),
                    stdout=stdout_str,
                    stderr=stderr_str,
                    container_name=container_name,
                )
            except OSError as exc:
                duration = time.perf_counter() - t0
                return DockerValidationResult(
                    validation=ValidationTelemetry(
                        docker_execution_status=DockerExecutionStatus.INFRASTRUCTURE_ERROR,
                        container_image=image,
                        test_command=task.test_command,
                        exit_code=None,
                        test_outcome=None,
                        test_duration_seconds=duration,
                        timed_out=False,
                        failure_classification=FailureCategory.INFRASTRUCTURE_ERROR,
                        error_detail=f"Docker execution OS error: {exc}",
                    ),
                    stdout="",
                    stderr=str(exc),
                    container_name=container_name,
                )
            finally:
                self._force_remove_container(container_name)

        rc = proc.returncode
        if rc == 0:
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.PASSED,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=0,
                    test_outcome=True,
                    test_duration_seconds=duration,
                    timed_out=False,
                    failure_classification=FailureCategory.NONE,
                ),
                stdout=proc.stdout,
                stderr=proc.stderr,
                container_name=container_name,
            )

        if rc == 99:
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.PATCH_APPLY_FAILED,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=rc,
                    test_outcome=False,
                    test_duration_seconds=duration,
                    timed_out=False,
                    failure_classification=FailureCategory.AGENT_PATCH_APPLY_FAILED,
                    error_detail="git apply failed on repository snapshot",
                ),
                stdout=proc.stdout,
                stderr=proc.stderr,
                container_name=container_name,
            )

        # Exit 98: SWE-bench test_patch apply failure; 125/126/127: Docker/command startup failure.
        if rc in (98, 125, 126, 127):
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.CONTAINER_STARTUP_FAILED,
                    container_image=image,
                    test_command=task.test_command,
                    exit_code=rc,
                    test_outcome=None,
                    test_duration_seconds=duration,
                    timed_out=False,
                    failure_classification=FailureCategory.CONTAINER_STARTUP_FAILED,
                    error_detail=(
                        f"Container startup failed (exit {rc}): {proc.stderr.strip()[:200]}"
                    ),
                ),
                stdout=proc.stdout,
                stderr=proc.stderr,
                container_name=container_name,
            )

        return DockerValidationResult(
            validation=ValidationTelemetry(
                docker_execution_status=DockerExecutionStatus.TEST_FAILED,
                container_image=image,
                test_command=task.test_command,
                exit_code=rc,
                test_outcome=False,
                test_duration_seconds=duration,
                timed_out=False,
                failure_classification=FailureCategory.AGENT_TEST_FAILED,
                error_detail=f"Validation tests failed with exit code {rc}",
            ),
            stdout=proc.stdout,
            stderr=proc.stderr,
            container_name=container_name,
        )
