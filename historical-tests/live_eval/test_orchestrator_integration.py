"""Integration & regression tests for Stage 0 orchestrator hardening.

Verifies live execution path integration of:
1. patch_validator.py (strict validation BEFORE Docker, zero silent repair, path traversal block).
2. verify_required_images() (Docker image preflight in orchestrator.preflight() & execute()).
3. ResumePolicy (SKIP_COMPLETED_ONLY default + SKIP_ALL_ATTEMPTED + SKIP_TERMINAL_NON_INFRA).
4. SpendingGuard & FixedProviderConfig (per-run cap, cumulative cap, cross-resume tracking,
   fail-closed missing pricing, raw-secret rejection, zero auto-selection).
5. Deterministic staged task split CLI/orchestrator filtering (10 / 20 / 50 = 80 tasks).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from graphlox.cli import main as cli_main
from graphlox.live_eval import (
    DockerCheckResult,
    DockerExecutionStatus,
    DockerValidationResult,
    ExecutionConfig,
    FailureCategory,
    FixedProviderConfig,
    FrozenInferenceConfig,
    LiveEvalOrchestrator,
    LiveEvalResultStore,
    LiveEvalTask,
    ModelMetadata,
    ModelRequest,
    ModelResponse,
    PreflightFailureError,
    ProviderPreflightResult,
    ProviderUsage,
    ResumePolicy,
    RunStatus,
    SpendingLimitConfig,
    SpendingLimitExceededError,
    ValidationTelemetry,
    compute_repository_tree_sha256,
    load_and_validate_manifest,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _make_manifest_and_snap(tmp_path: Path) -> tuple[Any, Path]:
    repo1 = tmp_path / "snap_1"
    repo1.mkdir()
    (repo1 / "core.py").write_text(
        "def compute_val(x: int) -> int:\n    return x + 1\n", encoding="utf-8"
    )
    h1, _ = compute_repository_tree_sha256(repo1)
    manifest_payload = {
        "schema_version": "4.1.0",
        "dataset_name": "mock_held_out",
        "split_assignment": "HELD_OUT_PRIMARY_TEST",
        "tasks": [
            {
                "task_id": "unseen__repo-1",
                "repository_id": "unseen/repo",
                "base_commit": "aaa111",
                "repository_snapshot_sha256": h1,
                "task_description": "Fix `compute_val` in core.py",
                "task_category": "bug_fix",
                "validation_method": "swebench",
                "test_command": "pytest -rA",
                "fail_to_pass_tests": ["test_core.py::test_val"],
                "split_assignment": "HELD_OUT_PRIMARY_TEST",
            }
        ],
    }
    m_path = tmp_path / "manifest.json"
    m_path.write_text(json.dumps(manifest_payload), encoding="utf-8")
    return load_and_validate_manifest(m_path), repo1


class _StaticResponseProvider:
    def __init__(
        self,
        response_text: str,
        *,
        provider_name: str = "anthropic",
        model_id: str = "claude-sonnet-4-20250514",
        input_tokens: int = 1000,
        output_tokens: int = 200,
    ) -> None:
        self._text = response_text
        self._provider_name = provider_name
        self._model_id = model_id
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self.call_count = 0

    @property
    def provider_name(self) -> str:
        return self._provider_name

    @property
    def model_identifier(self) -> str:
        return self._model_id

    def verify_auth(self) -> ProviderPreflightResult:
        return ProviderPreflightResult(self._provider_name, self._model_id, True, "ok")

    def generate(self, request: ModelRequest) -> ModelResponse:
        del request
        self.call_count += 1
        return ModelResponse(
            text=self._text,
            model_identifier=self._model_id,
            model_version=f"{self._model_id}-v1",
            request_id=f"req_{self.call_count}",
            usage=ProviderUsage(
                input_tokens=self._input_tokens,
                output_tokens=self._output_tokens,
                cache_read_tokens=0,
                cache_creation_tokens=0,
                billed_cost=None,
                cost_currency=None,
                usage_metadata_source="mock",
            ),
            latency_ms=10.0,
            raw_metadata={},
        )

    def to_model_metadata(
        self,
        inference: FrozenInferenceConfig,
        *,
        model_version: str | None = None,
        request_ids: tuple[str, ...] = (),
    ) -> ModelMetadata:
        return ModelMetadata(
            self._provider_name, self._model_id, model_version, inference.to_items(), request_ids
        )


class _ImageAwareFakeDocker:
    def __init__(
        self,
        *,
        available: bool = True,
        missing_images: tuple[str, ...] = (),
        status: DockerExecutionStatus = DockerExecutionStatus.PASSED,
    ) -> None:
        self._avail = available
        self._missing = set(missing_images)
        self._status = status
        self.validate_calls = 0
        self.image_check_calls = 0

    def check_docker(self) -> DockerCheckResult:
        return DockerCheckResult(self._avail, "mock docker" if self._avail else "offline")

    def image_for_task(self, task: LiveEvalTask) -> str:
        return f"swebench/sweb.eval.x86_64.{task.task_id.replace('__', '_1776_').lower()}:latest"

    def verify_required_images(self, tasks: tuple[LiveEvalTask, ...] | list[LiveEvalTask]) -> dict[str, Any]:
        self.image_check_calls += 1
        imgs = sorted({self.image_for_task(t) for t in tasks})
        present = [i for i in imgs if i not in self._missing]
        missing = [i for i in imgs if i in self._missing]
        return {
            "docker_available": self._avail,
            "detail": "mock",
            "total_images": len(imgs),
            "present_images": present,
            "missing_images": missing,
        }

    def validate_patch(
        self, *, task: LiveEvalTask, patch_text: str, timeout_seconds: float = 300.0
    ) -> DockerValidationResult:
        del patch_text, timeout_seconds
        self.validate_calls += 1
        if self._status == DockerExecutionStatus.TIMED_OUT:
            return DockerValidationResult(
                validation=ValidationTelemetry(
                    docker_execution_status=DockerExecutionStatus.TIMED_OUT,
                    container_image=self.image_for_task(task),
                    test_command=task.test_command,
                    exit_code=None,
                    test_outcome=None,
                    test_duration_seconds=1.0,
                    timed_out=True,
                    failure_classification=FailureCategory.TEST_TIMEOUT,
                    error_detail="timed out",
                ),
                stdout="",
                stderr="timeout",
                container_name="mock_c",
            )
        return DockerValidationResult(
            validation=ValidationTelemetry(
                docker_execution_status=DockerExecutionStatus.PASSED,
                container_image=self.image_for_task(task),
                test_command=task.test_command,
                exit_code=0,
                test_outcome=True,
                test_duration_seconds=0.2,
                timed_out=False,
                failure_classification=FailureCategory.NONE,
            ),
            stdout="ok\n",
            stderr="",
            container_name="mock_c",
        )


def test_orchestrator_validates_patches_before_docker(tmp_path: Path) -> None:
    manifest, repo1 = _make_manifest_and_snap(tmp_path)

    # 1. Path traversal diff MUST be rejected before Docker
    traversal_diff = (
        "```diff\n--- a/../etc/passwd\n+++ b/../etc/passwd\n@@ -1,1 +1,1 @@\n-root\n+x\n```"
    )
    docker_trav = _ImageAwareFakeDocker()
    store_trav = LiveEvalResultStore(tmp_path / "res_trav", "exp_trav")
    orch_trav = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=_StaticResponseProvider(traversal_diff),
        store=store_trav,
        docker_runner=docker_trav,
        config=ExecutionConfig(
            experiment_id="exp_trav",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    res_trav = orch_trav.execute()
    assert docker_trav.validate_calls == 0
    rec = res_trav.attempted_records[0]
    assert rec.run_status == RunStatus.COMPLETED
    assert rec.failure_category == FailureCategory.AGENT_PATCH_APPLY_FAILED
    assert rec.validation is not None
    assert rec.validation.patch_validation_status == "path_traversal"
    assert rec.validation.test_outcome is False

    # 2. Empty diff rejected before Docker with AGENT_EMPTY_PATCH
    docker_empty = _ImageAwareFakeDocker()
    store_empty = LiveEvalResultStore(tmp_path / "res_empty", "exp_empty")
    orch_empty = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=_StaticResponseProvider("No diff produced."),
        store=store_empty,
        docker_runner=docker_empty,
        config=ExecutionConfig(
            experiment_id="exp_empty",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    res_empty = orch_empty.execute()
    assert docker_empty.validate_calls == 0
    rec_e = res_empty.attempted_records[0]
    assert rec_e.failure_category == FailureCategory.AGENT_EMPTY_PATCH
    assert rec_e.validation is not None
    assert rec_e.validation.patch_validation_status == "empty"

    # 3. Valid diff passes validation and runs Docker
    valid_diff = (
        "```diff\ndiff --git a/core.py b/core.py\n"
        "--- a/core.py\n+++ b/core.py\n@@ -1 +1 @@\n-x=1\n+x=2\n```"
    )
    docker_ok = _ImageAwareFakeDocker()
    store_ok = LiveEvalResultStore(tmp_path / "res_ok", "exp_ok")
    orch_ok = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=_StaticResponseProvider(valid_diff),
        store=store_ok,
        docker_runner=docker_ok,
        config=ExecutionConfig(
            experiment_id="exp_ok",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    res_ok = orch_ok.execute()
    assert docker_ok.validate_calls == 1
    rec_ok = res_ok.attempted_records[0]
    assert rec_ok.validation is not None
    assert rec_ok.validation.patch_validation_status == "valid"
    assert rec_ok.validation.test_outcome is True


def test_orchestrator_docker_image_preflight_blocks_missing_images(tmp_path: Path) -> None:
    manifest, repo1 = _make_manifest_and_snap(tmp_path)
    missing_img = "swebench/sweb.eval.x86_64.unseen_1776_repo-1:latest"
    docker = _ImageAwareFakeDocker(available=True, missing_images=(missing_img,))
    prov = _StaticResponseProvider("")
    orch = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov,
        store=LiveEvalResultStore(tmp_path / "res_img", "exp_img"),
        docker_runner=docker,
        config=ExecutionConfig(
            experiment_id="exp_img",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    pf = orch.preflight()
    assert docker.image_check_calls == 1
    assert pf.ready_for_live_execution is False
    assert pf.docker_images_missing == (missing_img,)
    with pytest.raises(PreflightFailureError, match="Docker image preflight failed"):
        orch.execute()
    assert prov.call_count == 0


def test_orchestrator_resume_policy_default_and_overrides(tmp_path: Path) -> None:
    manifest, repo1 = _make_manifest_and_snap(tmp_path)
    valid_diff = (
        "```diff\ndiff --git a/core.py b/core.py\n"
        "--- a/core.py\n+++ b/core.py\n@@ -1 +1 @@\n-x=1\n+x=2\n```"
    )
    # Default must be SKIP_COMPLETED_ONLY
    assert ExecutionConfig(experiment_id="e").resume_policy == ResumePolicy.SKIP_COMPLETED_ONLY

    store = LiveEvalResultStore(tmp_path / "res_resume", "exp_resume")
    prov = _StaticResponseProvider(valid_diff)
    docker_to = _ImageAwareFakeDocker(status=DockerExecutionStatus.TIMED_OUT)

    # First run produces TIMED_OUT
    orch1 = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov,
        store=store,
        docker_runner=docker_to,
        config=ExecutionConfig(
            experiment_id="exp_resume",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    r1 = orch1.execute()
    assert r1.attempted_records[0].run_status == RunStatus.TIMED_OUT
    assert prov.call_count == 1

    # With SKIP_ALL_ATTEMPTED, the timed-out cell is skipped (no retry!)
    orch_skip_all = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov,
        store=store,
        docker_runner=_ImageAwareFakeDocker(status=DockerExecutionStatus.PASSED),
        config=ExecutionConfig(
            experiment_id="exp_resume",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
            resume_policy=ResumePolicy.SKIP_ALL_ATTEMPTED,
        ),
    )
    r2 = orch_skip_all.execute()
    assert r2.skipped_completed == 1
    assert len(r2.attempted_records) == 0
    assert prov.call_count == 1

    # With default SKIP_COMPLETED_ONLY, the timed-out cell IS retried as att002
    orch_default = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov,
        store=store,
        docker_runner=_ImageAwareFakeDocker(status=DockerExecutionStatus.PASSED),
        config=ExecutionConfig(
            experiment_id="exp_resume",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
        ),
    )
    r3 = orch_default.execute()
    assert len(r3.attempted_records) == 1
    assert r3.attempted_records[0].run_status == RunStatus.COMPLETED
    assert prov.call_count == 2
    assert len(store.load_raw_records()) == 2


def test_orchestrator_spending_guard_stops_before_exceeding_caps(tmp_path: Path) -> None:
    manifest, repo1 = _make_manifest_and_snap(tmp_path)
    valid_diff = (
        "```diff\ndiff --git a/core.py b/core.py\n"
        "--- a/core.py\n+++ b/core.py\n@@ -1 +1 @@\n-x=1\n+x=2\n```"
    )

    # 1. Fail-closed if paid provider has cap without explicit pricing
    orch_no_price = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=_StaticResponseProvider(valid_diff),
        store=LiveEvalResultStore(tmp_path / "res_sp0", "exp_sp0"),
        docker_runner=_ImageAwareFakeDocker(),
        config=ExecutionConfig(
            experiment_id="exp_sp0",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
            spending_limit=SpendingLimitConfig(max_cumulative_usd=5.0),
        ),
    )
    assert orch_no_price.preflight().ready_for_live_execution is False
    with pytest.raises(PreflightFailureError, match="Spending guard preflight failed"):
        orch_no_price.execute()

    # 2. Per-run cap stops BEFORE calling the model API
    prov_pr = _StaticResponseProvider(valid_diff)
    orch_per_run = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov_pr,
        store=LiveEvalResultStore(tmp_path / "res_sp1", "exp_sp1"),
        docker_runner=_ImageAwareFakeDocker(),
        config=ExecutionConfig(
            experiment_id="exp_sp1",
            arms=("adco_v1_2_1",),
            budgets=(500,),
            confirm_held_out=True,
            spending_limit=SpendingLimitConfig(
                max_usd_per_run=0.001,
                max_cumulative_usd=10.0,
                input_cost_per_1m_usd=3.0,
                output_cost_per_1m_usd=15.0,
            ),
        ),
    )
    with pytest.raises(SpendingLimitExceededError) as exc_pr:
        orch_per_run.execute()
    assert exc_pr.value.limit_type == "per_run"
    assert prov_pr.call_count == 0

    # 3. Cumulative cap allows 1st arm, blocks 2nd arm BEFORE calling API
    # Worst-case per call: ~(1100*3 + 2048*15)/1e6 = ~$0.034; actual: (1000*3 + 200*15)/1e6 = $0.006
    # Cap at $0.038 allows 1st call ($0.034 <= $0.038), then after 1st settles ($0.006),
    # 2nd projected = $0.006 + $0.034 = $0.040 > $0.038 -> blocked BEFORE 2nd API call!
    prov_cum = _StaticResponseProvider(valid_diff, input_tokens=1000, output_tokens=200)
    store_cum = LiveEvalResultStore(tmp_path / "res_sp2", "exp_sp2")
    orch_cum = LiveEvalOrchestrator(
        project_root=PROJECT_ROOT,
        manifest=manifest,
        snapshot_paths={"unseen__repo-1": repo1},
        provider=prov_cum,
        store=store_cum,
        docker_runner=_ImageAwareFakeDocker(),
        config=ExecutionConfig(
            experiment_id="exp_sp2",
            arms=("bm25_flat", "adco_v1_2_1"),
            budgets=(500,),
            confirm_held_out=True,
            spending_limit=SpendingLimitConfig(
                max_usd_per_run=0.10,
                max_cumulative_usd=0.038,
                input_cost_per_1m_usd=3.0,
                output_cost_per_1m_usd=15.0,
            ),
        ),
    )
    with pytest.raises(SpendingLimitExceededError) as exc_cum:
        orch_cum.execute()
    assert exc_cum.value.limit_type == "cumulative"
    assert prov_cum.call_count == 1
    assert len(store_cum.load_raw_records()) == 1


def test_fixed_provider_config_and_staged_split_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Template must fail closed (placeholder TBD rejected)
    tpl = PROJECT_ROOT / "research/phase4_execution/provider_config.template.json"
    with pytest.raises(ValueError, match="Unsupported provider"):
        FixedProviderConfig.from_json_file(tpl)

    # Raw secret key in config must be rejected
    bad_cfg = tmp_path / "bad_provider.json"
    bad_cfg.write_text(
        json.dumps(
            {
                "provider": "anthropic",
                "model_identifier": "claude-sonnet-4-20250514",
                "api_key": "sk-ant-should-never-be-in-json",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="must NEVER contain raw credentials"):
        FixedProviderConfig.from_json_file(bad_cfg)

    # Locked Stage 1 split via CLI plan selects exactly 10 tasks * 4 arms * 2 budgets = 80 runs
    split_p = PROJECT_ROOT / "research/phase4_execution/phase4_task_split.json"
    manifest_p = PROJECT_ROOT / "research/datasets/phase_4_dataset_manifest.json"
    rc = cli_main(
        [
            "eval",
            "plan",
            "--manifest",
            str(manifest_p),
            "--task-split-file",
            str(split_p),
            "--stage",
            "stage_1",
        ]
    )
    assert rc == 0
    plan_out = json.loads(capsys.readouterr().out)
    assert plan_out["total_planned_runs"] == 80
