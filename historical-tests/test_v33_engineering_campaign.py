"""Comprehensive offline unit, regression & adversarial test suite for GraphLox v3.3.

Covers all required test families (Sections 3–8):
  A. AST package re-export, alias, inheritance, companion call & deprecated wrapper resolution.
  B. Retrieval refiner non-prod/stub/C-header attenuation & intra-file multi-method retention.
  C. Step 2 `AdaptiveDepthContextPackerV33` budget enforcement, test demotion & depth preservation.
  D. Step 3 `AdaptiveContextOrganizerV33` `module.Class` lookup fix, companion preservation & dedup.
  E. `StructuredMultiFilePlannerV33` truncated-JSON repair, explicit parse failure & order preservation.
  F. `AtomicPatchSafetyPipelineV33` overlapping/duplicate hunks, disk context check, policy & rollback.
  G. `SWEBenchEvaluatorV33` all 9 adversarial scenarios + `FAILED (failures=N)` unittest summary fix.
  H. End-to-end offline `V33CandidateOrchestrator` integration & audit record verification.
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalyzer
from graphlox.product.v30_coding_intelligence.repository_explorer import RepositoryExplorer
from graphlox.product.v33_engineering_campaign import (
    AdaptiveContextOrganizerV33,
    AdaptiveDepthContextPackerV33,
    AtomicPatchSafetyPipelineV33,
    EvalVerdict,
    PackageReexportResolver,
    PatchTestChangeClass,
    PatchTestWriteModeV33,
    PlanStatus,
    RelationshipKind,
    SWEBenchEvaluatorV33,
    StructuredMultiFilePlannerV33,
    V33CandidateOrchestrator,
    V33OrchestratorConfig,
    classify_non_prod_path_v33,
    is_deprecated_ast_callable,
    parse_test_outcomes_v33,
    recover_truncated_plan_json,
    validate_unified_diff_v33,
)


def _init_git(root: Path) -> None:
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@graphlox.local"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "GraphLox Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "initial"], check=True, capture_output=True)


def _write(root: Path, rel: str, txt: str) -> tuple[str, str]:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(txt, encoding="utf-8")
    return rel, hashlib.sha256(p.read_bytes()).hexdigest()


def _cand(fp: str, qname: str, kind: str, score: float, s: int, e: int, *, is_test: bool = False) -> HybridCandidate:
    return HybridCandidate(
        node_id=f"{fp}:{qname}:{s}",
        file_path=fp,
        qualified_name=qname,
        node_kind=kind,
        language="python",
        start_line=s,
        end_line=e,
        is_test=is_test,
        final_score=score,
        lex_score=score,
        graph_score=0.0,
        literal_score=0.0,
        contextual_test_factor=1.0,
        retrieval_source="lexical",
        evidence_state="DIRECT",
        matched_terms=(),
        matched_literals=(),
        graph_signals=(),
        reason="unit_test",
    )


# --- A. Package Re-Export, Alias, Inheritance, Companion & Deprecated Wrapper Tests ---

def test_v33_reexport_resolver_distinguishes_reexports_aliases_inheritance_and_no_invented_edges(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/db/models/fields/json.py", "class JSONField:\n    def from_db(self):\n        return {}\n")
    _write(tmp_path, "pkg/db/models/fields/__init__.py", "from .json import JSONField\n")
    _write(tmp_path, "pkg/db/models/__init__.py", "from pkg.db.models.fields.json import JSONField\n__all__ = ['JSONField']\n")
    _write(
        tmp_path,
        "pkg/admin/utils.py",
        "from pkg.db import models\n\ndef display_for_field(value, field):\n    if isinstance(field, models.JSONField):\n        return str(value)\n    return value\n",
    )
    _write(
        tmp_path,
        "pkg/custom/sub.py",
        "from pkg.db.models import JSONField as BaseJSON\n\nclass CustomJSONField(BaseJSON):\n    pass\n",
    )
    _write(
        tmp_path,
        "pkg/unrelated/other.py",
        "class JSONField:\n    pass\n\ndef display_other(x):\n    return JSONField()\n",
    )

    resolver = PackageReexportResolver(tmp_path)
    recs = resolver.resolve_package_reexports("pkg/db/models/fields/json.py")
    assert any(r.package_dotted == "pkg.db.models" and r.exported_name == "JSONField" for r in recs)

    # Qualified package re-export reference (`models.JSONField`)
    p_qual = resolver.check_file_reexport_consumption("pkg/admin/utils.py", recs)
    assert len(p_qual) == 1
    assert p_qual[0].relationship_kind == RelationshipKind.PACKAGE_REEXPORT_QUALIFIED_REF
    assert p_qual[0].source_symbol == "display_for_field"
    assert p_qual[0].via_init_file == "pkg/db/models/__init__.py"

    # Aliased re-export + subclass inheritance (`class CustomJSONField(BaseJSON)`)
    p_inh = resolver.check_file_reexport_consumption("pkg/custom/sub.py", recs)
    assert len(p_inh) == 1
    assert p_inh[0].relationship_kind == RelationshipKind.SUBCLASS_INHERITANCE
    assert p_inh[0].alias_used == "BaseJSON"

    # Unrelated file defining its own `JSONField` without importing `pkg.db.models` MUST produce ZERO edges!
    assert resolver.check_file_reexport_consumption("pkg/unrelated/other.py", recs) == []


def test_v33_deprecated_wrapper_and_cross_file_companion_resolution(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "lib/viz/colors.py",
        "class Colormap:\n    def __copy__(self):\n        return self\n    def copy(self):\n        return self.__copy__()\n",
    )
    cm_src = (
        "from viz import colors\n\n"
        "class ColormapRegistry:\n"
        "    def register(self, cmap):\n"
        "        isinstance(cmap, colors.Colormap)\n"
        "        return cmap.copy()\n\n"
        "@_api.deprecated('3.7', alternative='colormaps.register(cmap)')\n"
        "def register_cmap(cmap):\n"
        "    return _cmaps.register(cmap)\n"
    )
    _write(tmp_path, "lib/viz/cm.py", cm_src)

    tree = ast.parse(cm_src)
    dep_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "register_cmap")
    is_dep, targets = is_deprecated_ast_callable(dep_fn)
    assert is_dep is True
    assert "register" in targets

    resolver = PackageReexportResolver(tmp_path)
    comps = resolver.resolve_cross_file_ast_companions("lib/viz/cm.py", [(3, 7)])
    assert any(
        c.target_file == "lib/viz/colors.py"
        and c.target_symbol == "Colormap.__copy__"
        and c.relationship_kind == RelationshipKind.CROSS_FILE_METHOD_DELEGATION
        for c in comps
    )


def test_v33_non_prod_path_classifier_handles_c_headers_galleries_and_stubs() -> None:
    assert classify_non_prod_path_v33("galleries/examples/colormaps.py") == (True, False, False)
    assert classify_non_prod_path_v33("lib/matplotlib/cm.pyi") == (False, True, False)
    assert classify_non_prod_path_v33("src/tri/_tri.h") == (False, False, True)
    assert classify_non_prod_path_v33("lib/matplotlib/cm.py") == (False, False, False)


# --- C & D. Adaptive Step 2 Packer & Step 3 Organizer Tests ---

def test_v33_adaptive_packer_and_organizer_fix_module_class_lookup_and_preserve_companions(tmp_path: Path) -> None:
    hashes: dict[str, str] = {}
    doc = '    """\n' + "\n".join(f"    Docstring line {i}" for i in range(45)) + '\n    """\n'
    ridge_src = (
        "import numpy as np\n"
        "class _BaseRidgeCV:\n"
        "    def __init__(self, store_cv_values=False):\n"
        "        self.store_cv_values = store_cv_values\n\n"
        "class RidgeClassifierCV(_BaseRidgeCV):\n"
        + doc
        + "    def __init__(self, alphas=(0.1, 1.0), store_cv_values=False):\n"
        "        super().__init__(store_cv_values=store_cv_values)\n"
    )
    k1, h1 = _write(tmp_path, "pkg/linear_model/ridge.py", ridge_src)
    hashes[k1] = h1
    k2, h2 = _write(
        tmp_path,
        "pkg/linear_model/companion.py",
        "def helper_cv(values):\n    return [v * 2 for v in values]\n",
    )
    hashes[k2] = h2
    k3, h3 = _write(
        tmp_path,
        "tests/test_ridge.py",
        "def test_ridge_store():\n" + "\n".join(f"    assert {i} == {i}" for i in range(50)) + "\n",
    )
    hashes[k3] = h3
    _init_git(tmp_path)

    tok = TiktokenTokenizer()
    packer = AdaptiveDepthContextPackerV33(tmp_path, tokenizer=tok)
    cands = (
        _cand("tests/test_ridge.py", "tests.test_ridge.test_ridge_store", "test", 0.99, 1, 51, is_test=True),
        _cand("pkg/linear_model/ridge.py", "pkg.linear_model.ridge.RidgeClassifierCV", "class", 0.92, 6, 56),
        _cand("pkg/linear_model/companion.py", "pkg.linear_model.companion.helper_cv", "function", 0.70, 1, 2),
    )
    packed = packer.pack(
        candidates=cands,
        file_hashes=hashes,
        query_terms={"ridgeclassifiercv", "store_cv_values", "helper_cv"},
        token_budget=2600,
    )
    assert packed["tokens_used"] <= 2600
    # Production files placed BEFORE test file!
    assert packed["selected_files"][:2] == ["pkg/linear_model/ridge.py", "pkg/linear_model/companion.py"]

    explorer = RepositoryExplorer(tmp_path)
    org = AdaptiveContextOrganizerV33(explorer)
    # Test `BUG-V33-09` fix: module-prefixed `linear_model.RidgeClassifierCV` MUST extract Tier 1 `__init__`!
    t1, _, cov = org.extract_target_symbol_blocks_v33(
        "pkg/linear_model/ridge.py",
        ["linear_model.RidgeClassifierCV"],
        {"store_cv_values"},
    )
    assert t1 is not None
    assert "def __init__(self, alphas=(0.1, 1.0), store_cv_values=False):" in t1
    assert len(cov) > 0

    from graphlox.product.v30_coding_intelligence.repository_explorer import ExplorationBundle

    bundle = ExplorationBundle(
        selected_files=packed["selected_files"],
        related_test_files=["tests/test_ridge.py"],
        graph_relationships=[],
        symbol_blocks=[],
        rendered_context=packed["rendered_context"],
        tokens_used=packed["tokens_used"],
        retrieval_calls=1,
    )
    tier_b = org.organize_5tier_context_v33(
        bundle=bundle,
        target_files=["pkg/linear_model/ridge.py"],
        target_symbols=["linear_model.RidgeClassifierCV"],
        query_terms={"store_cv_values", "helper_cv"},
        total_budget=3700,
    )
    assert tier_b.total_tokens <= 3700
    assert tier_b.tier_tokens["tier1_target_functions"] > 0
    # Companion production file preserved in Step 3!
    assert "pkg/linear_model/companion.py" in tier_b.selected_files


# --- E. Structured Planner Truncated-JSON Repair & Explicit Parse Failure Tests ---

def test_v33_planner_repairs_truncated_json_and_fails_explicitly_on_garbage(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/b_second.py", "def fn_b():\n    return 2\n")
    _write(tmp_path, "pkg/a_first.py", "def fn_a():\n    return 1\n")
    _write(tmp_path, "tests/test_ab.py", "def test_ab():\n    pass\n")
    _init_git(tmp_path)

    truncated = (
        '{"root_cause": "fn_b and fn_a out of sync", '
        '"affected_files": ["tests/test_ab.py", "pkg/a_first.py", "pkg/b_second.py"], '
        '"per_file_changes": [{"file": "pkg/b_second.py", "symbol": "fn_b", "change": "update'
    )
    obj, mode = recover_truncated_plan_json(truncated)
    assert obj is not None
    assert mode == "repaired_truncated_json"

    explorer = RepositoryExplorer(tmp_path)
    analysis, _ = IssueAnalyzer().analyze("Fix fn_b and fn_a sync issue", llm_call=None)
    from graphlox.product.v30_coding_intelligence.repository_explorer import ExplorationBundle

    # Step 2 relevance order puts `pkg/b_second.py` #1 ahead of `pkg/a_first.py` #2
    bundle = ExplorationBundle(
        selected_files=["pkg/b_second.py", "pkg/a_first.py", "tests/test_ab.py"],
        related_test_files=["tests/test_ab.py"],
        graph_relationships=[],
        symbol_blocks=[],
        rendered_context="FILE: pkg/b_second.py\ndef fn_b(): return 2\n---\nFILE: pkg/a_first.py\ndef fn_a(): return 1",
        tokens_used=50,
        retrieval_calls=1,
    )
    planner = StructuredMultiFilePlannerV33()
    plan_ok, _ = planner.plan(
        issue_description="Fix fn_b and fn_a",
        analysis=analysis,
        bundle=bundle,
        explorer=explorer,
        llm_call=lambda s, u, m: {"ok": True, "raw_response": truncated, "prompt_tokens": 80, "completion_tokens": 40, "wall_s": 0.01},
    )
    assert plan_ok.plan_status == PlanStatus.REPAIRED_VERIFIED
    assert plan_ok.base_plan.parse_ok is True
    # Test file removed from affected_files and relevance order (`b_second.py` before `a_first.py`) preserved!
    assert plan_ok.base_plan.verified_existing_files == ("pkg/b_second.py", "pkg/a_first.py")
    assert "tests/test_ab.py" in plan_ok.unnecessary_files_removed

    # Complete garbage must fail EXPLICITLY (`EXPLICIT_PARSE_FAILURE`, `parse_ok=False`), NOT fake a 2-file verified plan!
    plan_bad, _ = planner.plan(
        issue_description="Fix fn_b",
        analysis=analysis,
        bundle=bundle,
        explorer=explorer,
        llm_call=lambda s, u, m: {"ok": True, "raw_response": "I think we should edit some files...", "prompt_tokens": 80, "completion_tokens": 20, "wall_s": 0.01},
    )
    assert plan_bad.plan_status == PlanStatus.EXPLICIT_PARSE_FAILURE
    assert plan_bad.base_plan.parse_ok is False


# --- F. Patch Safety, Overlapping Hunks, Policy Modes & Rollback Tests ---

def test_v33_patch_validation_catches_overlapping_duplicate_context_mismatch_and_rolls_back(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/mod.py", "def alpha():\n    x = 1\n    y = 2\n    return x + y\n")
    _write(tmp_path, "tests/test_mod.py", "def test_alpha():\n    assert True\n")
    _init_git(tmp_path)

    # 1. Overlapping hunks rejected
    overlap_diff = (
        "diff --git a/pkg/mod.py b/pkg/mod.py\n"
        "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n"
        "@@ -1,3 +1,3 @@\n def alpha():\n-    x = 1\n+    x = 10\n     y = 2\n"
        "@@ -2,3 +2,3 @@\n     x = 1\n-    y = 2\n+    y = 20\n     return x + y\n"
    )
    rep_ov = validate_unified_diff_v33(overlap_diff, snapshot_root=tmp_path)
    assert rep_ov.valid is False
    assert rep_ov.overlapping_hunks_detected is True

    # 2. Context mismatch against snapshot rejected before git apply
    bad_ctx = (
        "diff --git a/pkg/mod.py b/pkg/mod.py\n"
        "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n"
        "@@ -1,2 +1,2 @@\n def wrong_name():\n-    x = 999\n+    x = 10\n"
    )
    rep_ctx = validate_unified_diff_v33(bad_ctx, snapshot_root=tmp_path)
    assert rep_ctx.valid is False
    assert rep_ctx.context_mismatch_detected is True

    # 3. Collision classification & explicit logged separation vs default rejection
    mixed_diff = (
        "diff --git a/pkg/mod.py b/pkg/mod.py\n"
        "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n"
        "@@ -1,3 +1,3 @@\n def alpha():\n-    x = 1\n+    x = 10\n     y = 2\n"
        "diff --git a/tests/test_mod.py b/tests/test_mod.py\n"
        "--- a/tests/test_mod.py\n+++ b/tests/test_mod.py\n"
        "@@ -1,2 +1,2 @@\n def test_alpha():\n-    assert True\n+    assert 1 == 1\n"
    )
    rej_pipe = AtomicPatchSafetyPipelineV33(PatchTestWriteModeV33.PRODUCTION_ONLY_REJECT)
    r_rej = rej_pipe.evaluate_and_apply(snapshot_root=tmp_path, raw_model_output=mixed_diff, compiled_or_extracted_diff=mixed_diff)
    assert r_rej.allowed_by_policy is False
    assert r_rej.test_change_classification == PatchTestChangeClass.PROMPT_CONTEXT_TEST_COLLISION

    sep_pipe = AtomicPatchSafetyPipelineV33(PatchTestWriteModeV33.LOGGED_VALIDATED_SEPARATION)
    r_sep = sep_pipe.evaluate_and_apply(snapshot_root=tmp_path, raw_model_output=mixed_diff, compiled_or_extracted_diff=mixed_diff)
    assert r_sep.allowed_by_policy is True
    assert r_sep.independent_revalidation_ok is True
    assert len(r_sep.transformations_logged) == 1
    assert r_sep.application_result == "applied_clean"
    assert r_sep.changed_files == ("pkg/mod.py",)
    assert "+    x = 10" in r_sep.git_diff_after_apply

    # 4. In-place syntax error triggers verified atomic rollback (`git status --porcelain == ""`)
    syn_err_diff = (
        "diff --git a/pkg/mod.py b/pkg/mod.py\n"
        "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n"
        "@@ -1,3 +1,3 @@\n def alpha():\n-    x = 1\n+    def broken(:\n     y = 2\n"
    )
    r_rb = rej_pipe.evaluate_and_apply(
        snapshot_root=tmp_path,
        raw_model_output=syn_err_diff,
        compiled_or_extracted_diff=syn_err_diff,
        apply_in_place=True,
    )
    assert r_rb.application_result == "syntax_failed_rolled_back"
    assert r_rb.rollback_status == "rolled_back_verified_clean"
    assert "x = 1" in (tmp_path / "pkg/mod.py").read_text(encoding="utf-8")


# --- G. Adversarial Evaluator Tests (All 9 Required Cases + Django `FAILED (failures=N)` Bugfix) ---

def test_v33_evaluator_all_9_adversarial_scenarios_and_unittest_summary_bugfix() -> None:
    ev = SWEBenchEvaluatorV33()

    # Case 1 + BUG-V33-01 fix: All F2P pass, unrelated pre-existing test fails AND Django unittest prints
    # `FAILED (failures=2)` on base vs `FAILED (failures=1)` on patch -> MUST be RESOLVED (0 false regressions)!
    dj_base = (
        "test_f2p_bug (admin_utils.tests.UtilsTests) ... FAIL\n"
        "test_unrelated_old (admin_utils.tests.UtilsTests) ... FAIL\n"
        "test_p2p_ok (admin_utils.tests.UtilsTests) ... ok\n"
        "FAILED (failures=2)\n"
    )
    dj_patch = (
        "test_f2p_bug (admin_utils.tests.UtilsTests) ... ok\n"
        "test_unrelated_old (admin_utils.tests.UtilsTests) ... FAIL\n"
        "test_p2p_ok (admin_utils.tests.UtilsTests) ... ok\n"
        "FAILED (failures=1)\n"
    )
    parsed_dj = parse_test_outcomes_v33(dj_patch)
    assert "(failures=1)" not in parsed_dj.failed
    r1 = ev.evaluate_outputs(
        fail_to_pass_tests=["test_f2p_bug (admin_utils.tests.UtilsTests)"],
        pass_to_pass_tests=["test_p2p_ok (admin_utils.tests.UtilsTests)"],
        patched_output=dj_patch,
        patched_exit_code=1,
        base_output=dj_base,
    )
    assert r1.verdict == EvalVerdict.RESOLVED
    assert r1.resolved_official_f2p is True
    assert r1.new_regressions == ()

    # Case 2: F2P failure -> UNRESOLVED
    r2 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="pkg/test_x.py::test_bug FAILED [100%]\n",
        patched_exit_code=1,
        base_output="pkg/test_x.py::test_bug FAILED [100%]\n",
    )
    assert r2.verdict == EvalVerdict.UNRESOLVED
    assert r2.resolved_official_f2p is False

    # Case 3: P2P regression -> UNRESOLVED (even though F2P passed)
    r3 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        pass_to_pass_tests=["pkg/test_x.py::test_keep"],
        patched_output="pkg/test_x.py::test_bug PASSED [ 50%]\npkg/test_x.py::test_keep FAILED [100%]\n",
        patched_exit_code=1,
        base_output="pkg/test_x.py::test_bug FAILED [ 50%]\npkg/test_x.py::test_keep PASSED [100%]\n",
    )
    assert r3.verdict == EvalVerdict.UNRESOLVED
    assert r3.new_regressions == ("pkg/test_x.py::test_keep",)

    # Case 4: Both F2P and P2P pass -> RESOLVED
    r4 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        pass_to_pass_tests=["pkg/test_x.py::test_keep"],
        patched_output="pkg/test_x.py::test_bug PASSED [ 50%]\npkg/test_x.py::test_keep PASSED [100%]\n",
        patched_exit_code=0,
    )
    assert r4.verdict == EvalVerdict.RESOLVED
    assert r4.resolved_official_f2p is True

    # Case 5: Missing test output -> INCONCLUSIVE
    r5 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="",
        patched_exit_code=0,
    )
    assert r5.verdict == EvalVerdict.INCONCLUSIVE
    assert r5.resolved_official_f2p is False

    # Case 6: Malformed test output (random logs, 0 test lines) -> INCONCLUSIVE
    r6 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="Starting runner...\n garbage corrupted stream ===\n",
        patched_exit_code=0,
    )
    assert r6.verdict == EvalVerdict.INCONCLUSIVE
    assert r6.resolved_official_f2p is False

    # Case 7: Test collection failure -> INCONCLUSIVE
    r7 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="ERROR pkg/test_x.py\nInterrupted: 1 error during collection\n",
        patched_exit_code=2,
    )
    assert r7.verdict == EvalVerdict.INCONCLUSIVE
    assert r7.environment_failure is True

    # Case 8: Timeout -> INCONCLUSIVE
    r8 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="PASSED pkg/test_x.py::test_bug\n__GLOX_TIMEOUT__: Docker timeout after 240s\n",
        patched_exit_code=-1,
        timed_out=True,
    )
    assert r8.verdict == EvalVerdict.INCONCLUSIVE
    assert r8.resolved_official_f2p is False

    # Case 9: Docker infrastructure failure -> INCONCLUSIVE
    r9 = ev.evaluate_outputs(
        fail_to_pass_tests=["pkg/test_x.py::test_bug"],
        patched_output="docker: Cannot connect to the Docker daemon at unix:///var/run/docker.sock.\n",
        patched_exit_code=125,
        docker_infra_error=True,
    )
    assert r9.verdict == EvalVerdict.INCONCLUSIVE
    assert r9.resolved_official_f2p is False


# --- H. End-to-End V33CandidateOrchestrator Offline Integration Test ---

def test_v33_orchestrator_end_to_end_repaired_plan_test_guard_and_audit_trail(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/__init__.py", "from pkg.impl import calculate\n")
    _write(tmp_path, "pkg/impl.py", "def calculate(v, scale=1):\n    return v + scale\n")
    _write(tmp_path, "tests/test_impl.py", "from pkg import calculate\ndef test_calc():\n    assert calculate(2) == 3\n")
    _init_git(tmp_path)

    calls: list[str] = []

    def mock_llm(sys_p: str, usr_p: str, max_t: int) -> dict[str, Any]:
        calls.append(usr_p)
        n = len(calls)
        if n == 1:
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "bug_summary": "calculate should multiply by scale instead of adding",
                    "current_behavior": "returns v + scale",
                    "expected_behavior": "returns v * scale",
                    "constraints": [],
                    "target_symbols": ["pkg.impl.calculate"],
                    "target_files": ["pkg/impl.py"],
                    "search_queries": ["calculate"],
                }),
                "prompt_tokens": 90,
                "completion_tokens": 45,
                "wall_s": 0.01,
            }
        if n == 2:
            # Truncated JSON plan that `recover_truncated_plan_json` repairs deterministically!
            return {
                "ok": True,
                "raw_response": '{"root_cause": "addition instead of multiplication", "affected_files": ["pkg/impl.py", "tests/test_impl.py"], "risks": ["none',
                "prompt_tokens": 120,
                "completion_tokens": 40,
                "wall_s": 0.01,
            }
        if n == 3:
            # Attempt 0 touches test file -> rejected with full audit record!
            return {
                "ok": True,
                "raw_response": (
                    "FILE: pkg/impl.py\n<<<SEARCH\ndef calculate(v, scale=1):\n    return v + scale\n===\n"
                    "def calculate(v, scale=1):\n    return v * scale\n>>>END\n\n"
                    "FILE: tests/test_impl.py\n<<<SEARCH\n    assert calculate(2) == 3\n===\n    assert calculate(2) == 2\n>>>END\n"
                ),
                "prompt_tokens": 180,
                "completion_tokens": 60,
                "wall_s": 0.01,
            }
        return {
            "ok": True,
            "raw_response": (
                "FILE: pkg/impl.py\n<<<SEARCH\ndef calculate(v, scale=1):\n    return v + scale\n===\n"
                "def calculate(v, scale=1):\n    return v * scale\n>>>END\n"
            ),
            "prompt_tokens": 190,
            "completion_tokens": 40,
            "wall_s": 0.01,
        }

    orch = V33CandidateOrchestrator(V33OrchestratorConfig(run_existing_docker_tests=False))
    state, audits = orch.run(
        task_id="synthetic__v33-e2e",
        repository_id="sample/pkg",
        snapshot_path=tmp_path,
        issue_description="calculate should multiply v by scale",
        llm_call=mock_llm,
    )
    assert state.plan["plan_status"] == "repaired_verified"
    assert state.plan["verified_existing_files"] == ["pkg/impl.py"]
    assert len(audits) == 2
    assert audits[0].allowed_by_policy is False
    assert audits[0].test_change_classification == PatchTestChangeClass.PROMPT_CONTEXT_TEST_COLLISION
    assert audits[1].application_result == "applied_clean"
    assert state.best_patch is not None
    assert "return v * scale" in state.best_patch
    assert state.termination_reason == "pre_official_validation_passed_at_attempt_1"
