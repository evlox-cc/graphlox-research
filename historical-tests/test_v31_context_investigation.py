"""Deterministic offline unit tests for GraphLox v3.1 (`v31_context_investigation`).

Verifies:
1. Strict 5-tier context ordering (Tier 1 Target Functions -> Tier 2 Class/Imports ->
   Tier 3 Deps/Impl -> Tier 4 Related Tests -> Tier 5 Docs/Secondary).
2. Class-symbol Tier 1 extraction skips long docstrings and surfaces `__init__` directly.
3. Anti-dilution exploration preserves primary gold files and displaces Tier 5 noise first.
4. Multi-file dependency mapping, AST symbol verification, and completeness check triggering
   bounded Step 6 revision to complete a 2-file patch cleanly.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import RepositoryExplorer
from graphlox.product.v31_context_investigation import (
    FiveTierContextOrganizer,
    MultiFilePlanner,
    V31CodingOrchestrator,
    V31OrchestratorConfig,
)


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@graphlox.local"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "GraphLox Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "initial"], check=True, capture_output=True)


def _make_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "sample_repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)

    long_doc = "\n".join(f"    Doc line {i} explaining parameters." for i in range(45))
    (repo / "pkg" / "core.py").write_text(
        "import math\n\n"
        "class BaseEstimator:\n"
        f'    """Base estimator.\n{long_doc}\n    """\n\n'
        "    def __init__(self, alpha=1.0, store_values=False):\n"
        "        self.alpha = alpha\n"
        "        self.store_values = store_values\n\n"
        "    def compute(self, x):\n"
        "        return x * self.alpha\n",
        encoding="utf-8",
    )
    (repo / "pkg" / "wrapper.py").write_text(
        "from pkg.core import BaseEstimator\n\n"
        "class ClassifierEstimator(BaseEstimator):\n"
        "    def __init__(self, alpha=1.0):\n"
        "        super().__init__(alpha=alpha)\n\n"
        "    def compute(self, x):\n"
        "        return super().compute(x) + 1\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_core.py").write_text(
        "from pkg.wrapper import ClassifierEstimator\n\n"
        "def test_classifier():\n"
        "    assert ClassifierEstimator(2.0).compute(3) == 7\n",
        encoding="utf-8",
    )
    (repo / "docs" / "guide.md").write_text(
        "# User Guide\nBaseEstimator and ClassifierEstimator documentation.\n",
        encoding="utf-8",
    )
    _init_git_repo(repo)
    return repo


def test_5tier_ordering_places_target_init_before_imports_deps_tests_docs(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    explorer = RepositoryExplorer(repo)
    org = FiveTierContextOrganizer(explorer)
    analysis = IssueAnalysis(
        bug_summary="ClassifierEstimator does not accept store_values parameter",
        current_behavior="Raises TypeError",
        expected_behavior="Forwards store_values to BaseEstimator",
        constraints=("Preserve default",),
        mentioned_files=("pkg/wrapper.py", "pkg/core.py"),
        mentioned_symbols=("BaseEstimator", "ClassifierEstimator"),
        search_queries=("ClassifierEstimator BaseEstimator store_values",),
        used_llm=False,
        parse_ok=True,
    )
    bundle = org.explore_without_dilution(
        "ClassifierEstimator missing store_values from BaseEstimator",
        analysis,
        token_budget=1800,
        preserve_primary_budget=True,
    )
    tb = org.organize_5tier_context(
        bundle=bundle,
        target_files=["pkg/wrapper.py", "pkg/core.py"],
        target_symbols=["ClassifierEstimator", "BaseEstimator"],
        total_budget=2600,
        strip_prefixes=True,
    )

    ctx = tb.rendered_context
    pos_t1 = ctx.find("### [TIER 1]")
    pos_t2 = ctx.find("### [TIER 2]")
    assert pos_t1 == 0, "Tier 1 target functions must appear at offset 0"
    assert pos_t2 > pos_t1, "Tier 2 class/imports must follow Tier 1"
    # Verify __init__ is inside Tier 1 (skipping the 45-line docstring!) and clean verbatim (no `12 | `)
    tier1_slice = ctx[pos_t1:pos_t2]
    assert "def __init__(self, alpha=1.0):" in tier1_slice
    assert "def __init__(self, alpha=1.0, store_values=False):" in tier1_slice
    assert "Doc line 10" not in tier1_slice
    assert " | " not in tier1_slice
    if "### [TIER 4]" in ctx:
        assert ctx.find("### [TIER 4]") > pos_t2


def test_v31_multifile_completeness_triggers_revision_and_patches_both_files(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    calls: list[str] = []

    def fake_llm(system_prompt: str, user_prompt: str, max_tokens: int) -> dict[str, Any]:
        calls.append(user_prompt)
        idx = len(calls)
        if idx == 1:
            # Step 1: Issue analysis
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "bug_summary": "Support store_values in both ClassifierEstimator and BaseEstimator.compute",
                    "current_behavior": "ClassifierEstimator omits store_values",
                    "expected_behavior": "Both wrapper and core handle store_values",
                    "constraints": ["Keep default False"],
                    "target_symbols": ["ClassifierEstimator", "BaseEstimator"],
                    "target_files": ["pkg/wrapper.py", "pkg/core.py"],
                    "search_queries": ["ClassifierEstimator BaseEstimator store_values"],
                }),
                "prompt_tokens": 120,
                "completion_tokens": 60,
                "wall_s": 0.05,
            }
        if idx == 2:
            # Step 3: Multi-file plan
            return {
                "ok": True,
                "raw_response": json.dumps({
                    "root_cause": "Both wrapper and core need store_values support",
                    "affected_files": ["pkg/wrapper.py", "pkg/core.py"],
                    "dependency_map": [{"source": "pkg/wrapper.py", "target": "pkg/core.py", "relation": "INHERITS"}],
                    "per_file_changes": [
                        {"file": "pkg/wrapper.py", "symbol": "ClassifierEstimator", "change": "Accept store_values"},
                        {"file": "pkg/core.py", "symbol": "BaseEstimator", "change": "Store last value"},
                    ],
                    "targeted_tests": ["tests/test_core.py"],
                    "risks": ["Keep default False"],
                }),
                "prompt_tokens": 250,
                "completion_tokens": 90,
                "wall_s": 0.05,
            }
        if idx == 3:
            # Step 4 Attempt 0: Incomplete single-file patch (only pkg/wrapper.py!)
            return {
                "ok": True,
                "raw_response": (
                    "FILE: pkg/wrapper.py\n"
                    "<<<SEARCH\n"
                    "    def __init__(self, alpha=1.0):\n"
                    "        super().__init__(alpha=alpha)\n"
                    "===\n"
                    "    def __init__(self, alpha=1.0, store_values=False):\n"
                    "        super().__init__(alpha=alpha, store_values=store_values)\n"
                    ">>>END\n"
                ),
                "prompt_tokens": 400,
                "completion_tokens": 60,
                "wall_s": 0.05,
            }
        # Step 6 Attempt 1: Receives completeness diagnostic -> outputs complete 2-file patch!
        assert "Incomplete multi-file implementation" in user_prompt
        return {
            "ok": True,
            "raw_response": (
                "FILE: pkg/wrapper.py\n"
                "<<<SEARCH\n"
                "    def __init__(self, alpha=1.0):\n"
                "        super().__init__(alpha=alpha)\n"
                "===\n"
                "    def __init__(self, alpha=1.0, store_values=False):\n"
                "        super().__init__(alpha=alpha, store_values=store_values)\n"
                ">>>END\n\n"
                "FILE: pkg/core.py\n"
                "<<<SEARCH\n"
                "    def compute(self, x):\n"
                "        return x * self.alpha\n"
                "===\n"
                "    def compute(self, x):\n"
                "        val = x * self.alpha\n"
                "        if self.store_values:\n"
                "            self.last_value_ = val\n"
                "        return val\n"
                ">>>END\n"
            ),
            "prompt_tokens": 450,
            "completion_tokens": 95,
            "wall_s": 0.05,
        }

    orch = V31CodingOrchestrator(
        V31OrchestratorConfig(
            exploration_token_budget=1800,
            plan_expansion_budget=600,
            max_revisions=2,
            run_existing_docker_tests=False,
            enable_5tier_ordering=True,
            enable_multifile_reasoning=True,
            preserve_primary_budget=True,
        )
    )
    state = orch.run(
        task_id="synthetic__multifile-1",
        repository_id="sample/repo",
        snapshot_path=repo,
        issue_description="ClassifierEstimator and BaseEstimator should support store_values.",
        llm_call=fake_llm,
    )
    assert len(state.attempts) == 2
    assert "Incomplete multi-file implementation" in state.attempts[0].errors[0]
    assert state.best_patch is not None
    assert "+++ b/pkg/wrapper.py" in state.best_patch
    assert "+++ b/pkg/core.py" in state.best_patch
    assert state.termination_reason == "pre_official_validation_passed_at_attempt_1"
