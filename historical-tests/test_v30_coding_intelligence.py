"""Unit & End-to-End Integration Tests for `v30-coding-intelligence-candidate-01`."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from graphlox.product.v29_debug import V29_DEBUG_VERSION, V29DebugEngine
from graphlox.product.v30_coding_intelligence import (
    V30_VERSION,
    CodingOrchestrator,
    OrchestratorConfig,
    RepositoryExplorer,
    WorkflowStage,
)


def _init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t.local"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)


def test_v30_full_7step_workflow_with_grounded_revision_and_syntax_recovery(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    long_doc = "\n".join(f"    Doc line {i} for RidgeModel." for i in range(90))
    (repo / "pkg/ridge.py").write_text(
        "class RidgeModel:\n"
        f'    """\n{long_doc}\n    """\n'
        "    def __init__(self, alpha=1.0):\n"
        "        self.alpha = alpha\n",
        encoding="utf-8",
    )
    (repo / "pkg/helper.py").write_text(
        "def default_alpha():\n    return 1.0\n",
        encoding="utf-8",
    )
    _init_git_repo(repo)

    # Scripted deterministic LLM verifying:
    # Call 1 (IssueAnalyzer): JSON analysis
    # Call 2 (ImplementationPlanner): JSON plan targeting RidgeModel.__init__ -> triggers exact symbol fetch!
    # Call 3 (Attempt 0 - Implementation): intentionally sends a mismatched SEARCH block!
    # Call 4 (Attempt 1 - Revision 1): verifies RevisionController sent real disk lines, emits SyntaxError!
    # Call 5 (Attempt 2 - Revision 2): verifies SyntaxError feedback, emits valid multi-file fix!
    call_idx = {"n": 0}
    seen_prompts: list[str] = []

    def mock_llm(system_prompt: str, user_prompt: str, max_tokens: int) -> dict[str, Any]:
        call_idx["n"] += 1
        seen_prompts.append(user_prompt)
        n = call_idx["n"]
        if n == 1:
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "bug_summary": "RidgeModel.__init__ misses store_cv_values parameter.",
                    "current_behavior": "TypeError when store_cv_values is passed.",
                    "expected_behavior": "Accept store_cv_values=False and store it on self.",
                    "constraints": ["Preserve alpha default."],
                    "target_symbols": ["RidgeModel.__init__"],
                    "target_files": ["pkg/ridge.py"],
                    "search_queries": ["RidgeModel __init__ alpha"],
                }),
                "prompt_tokens": 120, "completion_tokens": 60, "wall_s": 0.1,
            }
        if n == 2:
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "root_cause": "RidgeModel.__init__ lacks store_cv_values.",
                    "files_to_modify": ["pkg/ridge.py", "pkg/helper.py"],
                    "symbols_to_modify": ["RidgeModel.__init__", "default_alpha"],
                    "proposed_changes": ["Add store_cv_values=False to __init__."],
                    "risks": ["Preserve existing signature defaults."],
                }),
                "prompt_tokens": 250, "completion_tokens": 70, "wall_s": 0.1,
            }
        if n == 3:
            # Attempt 0: mismatched SEARCH anchor!
            return {
                "ok": True,
                "raw_response": (
                    "FILE: pkg/ridge.py\n<<<SEARCH\n    def __init__(self, alpha=2.0):\n===\n"
                    "    def __init__(self, alpha=1.0, store_cv_values=False):\n>>>END\n"
                ),
                "prompt_tokens": 400, "completion_tokens": 50, "wall_s": 0.1,
            }
        if n == 4:
            # Revision 1: must have received exact real disk lines from RevisionController!
            assert "def __init__(self, alpha=1.0):" in user_prompt
            # Emit a patch with a SyntaxError to test AST validation feedback!
            return {
                "ok": True,
                "raw_response": (
                    "FILE: pkg/ridge.py\n<<<SEARCH\n    def __init__(self, alpha=1.0):\n        self.alpha = alpha\n===\n"
                    "    def __init__(self, alpha=1.0, store_cv_values=False)\n        self.alpha = alpha\n>>>END\n"
                ),
                "prompt_tokens": 420, "completion_tokens": 55, "wall_s": 0.1,
            }
        # Revision 2: must have received SyntaxError feedback -> emit clean valid multi-file fix!
        assert "SyntaxError" in user_prompt
        return {
            "ok": True,
            "raw_response": (
                "FILE: pkg/ridge.py\n<<<SEARCH\n    def __init__(self, alpha=1.0):\n        self.alpha = alpha\n===\n"
                "    def __init__(self, alpha=1.0, store_cv_values=False):\n        self.alpha = alpha\n        self.store_cv_values = store_cv_values\n>>>END\n\n"
                "FILE: pkg/helper.py\n<<<SEARCH\ndef default_alpha():\n    return 1.0\n===\n"
                "def default_alpha():\n    return 1.0  # verified\n>>>END\n"
            ),
            "prompt_tokens": 440, "completion_tokens": 80, "wall_s": 0.1,
        }

    orch = CodingOrchestrator(OrchestratorConfig(max_revisions=2, run_existing_docker_tests=False))
    state = orch.run(
        task_id="synthetic__ridge-1",
        repository_id="synthetic/repo",
        snapshot_path=repo,
        issue_description="RidgeModel.__init__ raises TypeError when store_cv_values=True is passed.",
        llm_call=mock_llm,
        state_dir=tmp_path / "state",
    )

    assert V30_VERSION == "3.0.0-ci-rc1"
    assert state.stage == WorkflowStage.FINAL_READY
    assert state.model_calls == 5
    assert state.retrieval_calls >= 1
    assert len(state.attempts) == 3
    assert not state.attempts[0].compile_ok
    assert state.attempts[1].patch_applied and not state.attempts[1].syntax_ok
    assert state.attempts[2].patch_applied and state.attempts[2].syntax_ok
    assert state.best_attempt_index == 2
    assert state.best_patch is not None
    assert "store_cv_values" in state.best_patch
    assert "pkg/helper.py" in state.best_patch
    assert state.plan["verified_existing_files"] == ["pkg/ridge.py", "pkg/helper.py"]
    assert state.issue_analysis["parse_ok"] is True

    # Verify frozen v2.9 remains completely untouched
    assert V29DebugEngine(repo, state_dir=tmp_path / "v29_st").context("RidgeModel", token_budget=500)["version"] == V29_DEBUG_VERSION


def test_v30_explorer_tools_symbol_source_and_anchor_search(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text(
        "class Foo:\n"
        "    def bar(self, x):\n"
        "        return x + 1\n",
        encoding="utf-8",
    )
    exp = RepositoryExplorer(tmp_path, state_dir=tmp_path / "st")
    blk = exp.get_symbol_source("m.py", "Foo.bar")
    assert blk is not None and "def bar(self, x):" in blk["rendered"]
    anchor = exp.find_closest_anchor_lines("m.py", "def bar(self, y):\n    return y + 2")
    assert anchor is not None and "def bar(self, x):" in anchor
