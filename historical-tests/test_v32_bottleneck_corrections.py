"""Comprehensive deterministic unit, edge-case, and integration tests for GraphLox v3.2."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from graphlox.product.v32_bottleneck_corrections import (
    SWEBenchTestEvaluator,
    TestFileWriteMode,
    TestFileWritePolicy,
    V32CandidateOrchestrator,
    V32OrchestratorConfig,
    filter_production_affected_files,
    is_test_file_path,
    parse_test_outcomes,
    should_enforce_multifile_completeness,
)
from graphlox.product.v32_bottleneck_corrections.retrieval_fixes import (
    clean_and_boost_issue_query,
    is_extra_non_prod_or_stub,
)


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@graphlox.local"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "GraphLox Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "initial"], check=True, capture_output=True)


# --- RC-01: Evaluation Harness Tests ---

def test_rc01_evaluator_resolves_when_all_f2p_pass_and_only_preexisting_fails_remain() -> None:
    base_out = (
        "FAILED test_requests.py::RequestsTestCase::test_DIGESTAUTH_QUOTES_QOP_VALUE\n"
        "FAILED test_requests.py::RequestsTestCase::test_conflicting_post_params\n"
        "PASSED test_requests.py::RequestsTestCase::test_user_agent_transfers\n"
    )
    patch_out = (
        "PASSED test_requests.py::RequestsTestCase::test_DIGESTAUTH_QUOTES_QOP_VALUE\n"
        "PASSED test_requests.py::RequestsTestCase::test_user_agent_transfers\n"
        "FAILED test_requests.py::RequestsTestCase::test_conflicting_post_params\n"
    )
    ev = SWEBenchTestEvaluator()
    res = ev.evaluate_outputs(
        fail_to_pass_tests=[
            "test_requests.py::RequestsTestCase::test_DIGESTAUTH_QUOTES_QOP_VALUE",
            "test_requests.py::RequestsTestCase::test_user_agent_transfers",
        ],
        patched_output=patch_out,
        patched_exit_code=1,
        base_output=base_out,
    )
    assert res.all_fail_to_pass_passed is True
    assert res.new_regressions == ()
    assert res.pre_existing_failures == ("test_requests.py::RequestsTestCase::test_conflicting_post_params",)
    assert res.resolved_official_f2p is True


def test_rc01_evaluator_edge_cases_f2p_fail_p2p_regression_missing_collection_failclosed() -> None:
    ev = SWEBenchTestEvaluator()
    base_out = "FAILED pkg/test_a.py::test_bug\nPASSED pkg/test_a.py::test_existing_ok\n"

    # 1. Explicit pass_to_pass regression must fail resolution even if all F2P pass
    reg_out = "PASSED pkg/test_a.py::test_bug\nFAILED pkg/test_a.py::test_existing_ok\n"
    r_reg = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_a.py::test_bug"],
        pass_to_pass_tests=["pkg/test_a.py::test_existing_ok"],
        patched_output=reg_out,
        patched_exit_code=1,
        base_output=base_out,
    )
    assert r_reg.all_fail_to_pass_passed is True
    assert "pkg/test_a.py::test_existing_ok" in r_reg.new_regressions
    assert r_reg.resolved_official_f2p is False

    # 2. Missing F2P test (never executed) must fail resolution
    r_miss = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_a.py::test_never_ran"],
        patched_output="PASSED pkg/test_a.py::test_existing_ok\n",
        patched_exit_code=0,
        base_output=base_out,
    )
    assert r_miss.fail_to_pass_results["pkg/test_a.py::test_never_ran"] == "MISSING"
    assert r_miss.resolved_official_f2p is False

    # 3. Collection / SyntaxError must set environment_failure=True and resolved=False
    coll_out = "ERROR pkg/test_a.py\n!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!\n"
    r_coll = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_a.py::test_bug"],
        patched_output=coll_out,
        patched_exit_code=2,
        base_output=base_out,
    )
    assert r_coll.environment_failure is True
    assert r_coll.resolved_official_f2p is False

    # 4. Fail-closed when base_output=None and ANY failure exists
    r_fc = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_a.py::test_bug"],
        patched_output=reg_out,
        patched_exit_code=1,
        base_output=None,
    )
    assert r_fc.resolved_official_f2p is False

    # 5. Django unittest single-line & multi-line docstring test formats
    dj_out = (
        "test_acreate (async.test_async_related_managers.AsyncRelatedManagersOperationTest) ... ok\n"
        "test_doc (generic_relations.tests.ProxyRelatedModelTest)\n"
        "When for_concrete_model is False ... ok\n"
        "test_other (async.test_async_related_managers.AsyncRelatedManagersOperationTest) ... FAIL\n"
    )
    parsed = parse_test_outcomes(dj_out)
    assert "test_acreate (async.test_async_related_managers.AsyncRelatedManagersOperationTest)" in parsed.passed
    assert "test_doc (generic_relations.tests.ProxyRelatedModelTest)" in parsed.passed
    assert "test_other (async.test_async_related_managers.AsyncRelatedManagersOperationTest)" in parsed.failed


# --- RC-02: Patch Safety Policy & False-Positive Protection Tests ---

def test_rc02_test_path_classifier_no_false_positives_on_production_files() -> None:
    # True test files
    for tp in (
        "sklearn/linear_model/tests/test_ridge.py",
        "test_requests.py",
        "tests/admin_utils/tests.py",
        "testing/test_unittest.py",
        "pkg/foo_test.py",
    ):
        assert is_test_file_path(tp) is True, f"Expected test path: {tp}"

    # Legitimate production files containing 'test' substrings MUST NOT be blocked!
    for pp in (
        "src/_pytest/unittest.py",
        "src/_pytest/python.py",
        "pkg/contest.py",
        "pkg/latest.py",
        "pkg/backtest.py",
        "pkg/attestation.py",
        "django/contrib/admin/utils.py",
        "lib/matplotlib/cm.py",
        "sklearn/linear_model/ridge.py",
    ):
        assert is_test_file_path(pp) is False, f"False positive on production file: {pp}"


def test_rc02_patch_safety_policy_modes_and_test_only_rejection() -> None:
    sample_diff = (
        "diff --git a/sklearn/linear_model/ridge.py b/sklearn/linear_model/ridge.py\n"
        "--- a/sklearn/linear_model/ridge.py\n"
        "+++ b/sklearn/linear_model/ridge.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-old\n"
        "+new\n"
        "diff --git a/sklearn/linear_model/tests/test_ridge.py b/sklearn/linear_model/tests/test_ridge.py\n"
        "--- a/sklearn/linear_model/tests/test_ridge.py\n"
        "+++ b/sklearn/linear_model/tests/test_ridge.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-t_old\n"
        "+t_new\n"
    )
    rej = TestFileWritePolicy(TestFileWriteMode.PRODUCTION_ONLY_REJECT).evaluate_patch(sample_diff)
    assert rej.allowed is False
    assert rej.blocked_test_files == ("sklearn/linear_model/tests/test_ridge.py",)

    strip = TestFileWritePolicy(TestFileWriteMode.PRODUCTION_ONLY_STRIP).evaluate_patch(sample_diff)
    assert strip.allowed is True
    assert strip.production_files == ("sklearn/linear_model/ridge.py",)
    assert strip.filtered_patch is not None
    assert "test_ridge.py" not in strip.filtered_patch
    assert "ridge.py" in strip.filtered_patch

    allow = TestFileWritePolicy(TestFileWriteMode.ALLOW_TESTS).evaluate_patch(sample_diff)
    assert allow.allowed is True
    assert allow.filtered_patch == sample_diff

    test_only = (
        "diff --git a/tests/test_x.py b/tests/test_x.py\n"
        "--- a/tests/test_x.py\n"
        "+++ b/tests/test_x.py\n"
        "@@ -1 +1 @@\n-a\n+b\n"
    )
    strip_only = TestFileWritePolicy(TestFileWriteMode.PRODUCTION_ONLY_STRIP).evaluate_patch(test_only)
    assert strip_only.allowed is False


# --- RC-03, RC-04, RC-05: Retrieval & Planning Safety Tests ---

def test_rc03_rc04_rc05_no_false_positives_and_fallback_guard() -> None:
    assert is_extra_non_prod_or_stub("galleries/users_explain/colors/colormaps.py") == (True, False)
    assert is_extra_non_prod_or_stub("tools/boilerplate.py") == (True, False)
    assert is_extra_non_prod_or_stub("lib/matplotlib/axes/_axes.pyi") == (False, True)
    # Legitimate production files MUST NOT be flagged as non-prod or stub
    for pp in ("pkg/devtools/core.py", "django/utils/encoding.py", "lib/matplotlib/cm.py", "lib/matplotlib/colors.py"):
        assert is_extra_non_prod_or_stub(pp) == (False, False)

    cleaned = clean_and_boost_issue_query(
        "Admin display unicode in JSONFields\n(last modified by ZhaoQi99)\nhttps://github.com/adamchainz/django-mysql/pull/714"
    )
    assert "github.com" not in cleaned
    assert "ZhaoQi99" not in cleaned
    assert cleaned.count("Admin display unicode in JSONFields") == 3

    prod, tests = filter_production_affected_files(
        ["sklearn/linear_model/ridge.py", "sklearn/linear_model/tests/test_ridge.py"]
    )
    assert prod == ["sklearn/linear_model/ridge.py"]
    assert tests == ["sklearn/linear_model/tests/test_ridge.py"]
    assert should_enforce_multifile_completeness(plan_parse_ok=False, verified_production_files=["a.py", "b.py"]) is False
    assert should_enforce_multifile_completeness(plan_parse_ok=True, verified_production_files=["a.py", "b.py"]) is True


# --- Phase 5: End-to-End Offline V32CandidateOrchestrator Integration Test ---

def test_v32_orchestrator_blocks_test_edit_recovers_on_revision_and_respects_fallback_guard(tmp_path: Path) -> None:
    repo = tmp_path / "v32_integ_repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "galleries").mkdir(parents=True)
    (repo / "pkg" / "core.py").write_text(
        "def compute_value(x, store=False):\n    return x * 2\n",
        encoding="utf-8",
    )
    (repo / "pkg" / "helper.py").write_text(
        "def unrelated_helper(y):\n    return y + 1\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_core.py").write_text(
        "from pkg.core import compute_value\n\ndef test_compute():\n    assert compute_value(2) == 4\n",
        encoding="utf-8",
    )
    (repo / "galleries" / "demo_compute.py").write_text(
        "# compute_value compute_value compute_value demo gallery\n",
        encoding="utf-8",
    )
    _init_git_repo(repo)

    calls: list[str] = []

    def mock_llm(system_prompt: str, user_prompt: str, max_tokens: int) -> dict[str, Any]:
        calls.append(user_prompt)
        idx = len(calls)
        if idx == 1:
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "bug_summary": "compute_value should return x * 3 when store=True",
                    "current_behavior": "always returns x * 2",
                    "expected_behavior": "returns x * 3 when store=True",
                    "constraints": ["Keep default store=False"],
                    "target_symbols": ["compute_value"],
                    "target_files": ["pkg/core.py"],
                    "search_queries": ["compute_value"],
                }),
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "wall_s": 0.01,
            }
        if idx == 2:
            # Simulate truncated/unparseable plan JSON (plan_parse_ok=False!)
            # Fallback will list ['pkg/core.py', 'pkg/helper.py'], yet RC-05 MUST NOT force editing helper.py!
            return {"ok": True, "raw_response": '{"root_cause": "truncated...', "prompt_tokens": 150, "completion_tokens": 40, "wall_s": 0.01}
        if idx == 3:
            # Attempt 0: Model modifies BOTH pkg/core.py AND tests/test_core.py -> RC-02 MUST reject!
            return {
                "ok": True,
                "raw_response": (
                    "FILE: pkg/core.py\n<<<SEARCH\ndef compute_value(x, store=False):\n    return x * 2\n===\n"
                    "def compute_value(x, store=False):\n    return x * 3 if store else x * 2\n>>>END\n\n"
                    "FILE: tests/test_core.py\n<<<SEARCH\ndef test_compute():\n    assert compute_value(2) == 4\n===\n"
                    "def test_compute():\n    assert compute_value(2, store=True) == 6\n>>>END\n"
                ),
                "prompt_tokens": 200,
                "completion_tokens": 70,
                "wall_s": 0.01,
            }
        # Attempt 1: Receives RC-02 block message -> emits production-only patch!
        assert "Test-file modification blocked" in user_prompt
        return {
            "ok": True,
            "raw_response": (
                "FILE: pkg/core.py\n<<<SEARCH\ndef compute_value(x, store=False):\n    return x * 2\n===\n"
                "def compute_value(x, store=False):\n    return x * 3 if store else x * 2\n>>>END\n"
            ),
            "prompt_tokens": 210,
            "completion_tokens": 45,
            "wall_s": 0.01,
        }

    orch = V32CandidateOrchestrator(
        V32OrchestratorConfig(
            exploration_token_budget=1800,
            plan_expansion_budget=600,
            max_revisions=2,
            run_existing_docker_tests=False,
            test_file_write_mode=TestFileWriteMode.PRODUCTION_ONLY_REJECT,
        )
    )
    state = orch.run(
        task_id="synthetic__v32-integ-1",
        repository_id="sample/repo",
        snapshot_path=repo,
        issue_description="compute_value should return x * 3 when store=True",
        llm_call=mock_llm,
    )
    assert state.plan["parse_ok"] is False
    assert len(state.attempts) == 2
    assert "Test-file modification blocked" in state.attempts[0].errors[0]
    assert state.best_patch is not None
    assert "+++ b/pkg/core.py" in state.best_patch
    assert "tests/test_core.py" not in state.best_patch
    # RC-05 verified: completed immediately at Attempt 1 without forcing bogus edit to pkg/helper.py!
    assert state.termination_reason == "pre_official_validation_passed_at_attempt_1"
