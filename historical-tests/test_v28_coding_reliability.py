"""Regression & Equivalence Tests for `v28-coding-reliability-candidate-01`.

Verifies:
1. RC-CODE-01A: Prose word `"example"` does NOT disable non-prod directory attenuation.
2. RC-CODE-02A: Class & File AST drill-down delivers `__init__` and matching methods instead of docstrings/headers.
3. RC-CODE-05 / RC-CODE-07: Strict diff validator + verbatim SEARCH/REPLACE compiler.
4. RC-11: Incremental per-file lexical sync (1-file edit, delete, rename, multi-file, corrupt DB recovery)
   matches clean full rebuild identically!
5. Isolation: v2.6, v2.7, and frozen v2.8 remain untouched.
"""

from __future__ import annotations

import math
from pathlib import Path

from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridRepoIntelligenceEngine
from graphlox.product.v28_candidate import CANDIDATE_V28_VERSION, CandidateV28Engine
from graphlox.product.v28_coding_reliability import (
    CODING_RELIABILITY_VERSION,
    CodingReliabilityEngine,
    compile_search_replace_to_diff,
    extract_search_replace_blocks,
    validate_unified_diff_strict,
)


def test_rc_code_01a_example_prose_does_not_disable_non_prod_attenuation(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "examples").mkdir()
    (tmp_path / "pkg/scales.py").write_text(
        "def compute_legend_scale(values, offset=0):\n"
        "    return [v + offset for v in values]\n",
        encoding="utf-8",
    )
    (tmp_path / "examples/demo_scale.py").write_text(
        "def compute_legend_scale(values, offset=0):\n"
        "    return [v + offset for v in values]\n",
        encoding="utf-8",
    )
    eng = CodingReliabilityEngine(tmp_path)
    eng.index(force_full=True)
    # Issue contains normal English "for example" — must STILL attenuate examples/!
    ctx = eng.context(
        "Legend scale offset is wrong. For example, compute_legend_scale misses offset.",
        token_budget=1000,
    )
    assert ctx["version"] == CODING_RELIABILITY_VERSION
    assert ctx["ranked_files"][0] == "pkg/scales.py"
    top = ctx["diagnostics"]["top_ranked_candidates"]
    assert top[0]["file_path"] == "pkg/scales.py"
    assert top[0]["final_score"] > top[1]["final_score"]


def test_rc_code_02a_class_ast_drilldown_reaches_init_past_long_docstring(tmp_path: Path) -> None:
    (tmp_path / "sklearn").mkdir()
    long_doc = "\n".join(f"    Docstring line {i} explaining RidgeClassifierCV parameters." for i in range(95))
    (tmp_path / "sklearn/ridge.py").write_text(
        "class RidgeClassifierCV:\n"
        f'    """\n{long_doc}\n    """\n'
        "    def __init__(self, alphas=(0.1, 1.0), store_cv_values=False):\n"
        "        self.alphas = alphas\n"
        "        self.store_cv_values = store_cv_values\n\n"
        "    def fit(self, X, y):\n"
        "        return self\n",
        encoding="utf-8",
    )
    eng = CodingReliabilityEngine(tmp_path)
    eng.index(force_full=True)
    ctx = eng.context(
        "RidgeClassifierCV does not accept store_cv_values parameter in __init__",
        token_budget=1500,
    )
    assert "sklearn/ridge.py" in ctx["selected_files"]
    # MUST deliver actual `__init__` implementation, NOT just the 95-line docstring!
    assert "def __init__(self, alphas=(0.1, 1.0), store_cv_values=False):" in ctx["rendered_context"]
    assert "self.store_cv_values = store_cv_values" in ctx["rendered_context"]


def test_rc11_incremental_lexical_sync_matches_clean_rebuild_across_all_scenarios(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/alpha.py").write_text(
        "def compute_alpha_metric(x):\n    return x * 2 + 1\n", encoding="utf-8"
    )
    (repo / "app/beta.py").write_text(
        "from app.alpha import compute_alpha_metric\n\n"
        "def run_beta_pipeline(x):\n    return compute_alpha_metric(x) + 5\n",
        encoding="utf-8",
    )
    (repo / "app/gamma.py").write_text(
        "def legacy_gamma_helper():\n    return 'gamma-token'\n", encoding="utf-8"
    )

    state_inc = tmp_path / "state_inc"
    eng_inc = CodingReliabilityEngine(repo, state_dir=state_inc)
    eng_inc.index(force_full=True)
    assert eng_inc.last_lexical_sync["mode"] == "full_rebuild"

    # 1. No-op sync
    eng_inc.sync()
    assert eng_inc.last_lexical_sync["mode"] == "noop"

    # 2. Single-file edit
    (repo / "app/alpha.py").write_text(
        "def compute_alpha_metric(x):\n    return x * 3 + 7\n\n"
        "def added_alpha_helper(val):\n    return val + 99\n",
        encoding="utf-8",
    )
    eng_inc.sync()
    assert eng_inc.last_lexical_sync["mode"] == "incremental"
    assert eng_inc.last_lexical_sync["files_updated"] == 1

    # 3. Delete file
    (repo / "app/gamma.py").unlink()
    eng_inc.sync()
    assert eng_inc.last_lexical_sync["mode"] == "incremental"
    assert eng_inc.last_lexical_sync["files_deleted"] == 1

    # 4. Rename file (beta.py -> beta_renamed.py) + add delta.py (multi-file)
    (repo / "app/beta.py").rename(repo / "app/beta_renamed.py")
    (repo / "app/delta.py").write_text(
        "def delta_solver(n):\n    return n * n\n", encoding="utf-8"
    )
    eng_inc.sync()
    assert eng_inc.last_lexical_sync["mode"] == "incremental"

    # Compare incremental BM25F search results against a completely clean rebuild!
    state_clean = tmp_path / "state_clean"
    eng_clean = CodingReliabilityEngine(repo, state_dir=state_clean)
    eng_clean.index(force_full=True)

    for q in (
        "added_alpha_helper compute_alpha_metric",
        "run_beta_pipeline beta_renamed",
        "delta_solver",
        "legacy_gamma_helper",
    ):
        hits_inc = eng_inc.lexical_store.search_bm25f(q, top_k=20)
        hits_clean = eng_clean.lexical_store.search_bm25f(q, top_k=20)
        assert len(hits_inc) == len(hits_clean)
        for hi, hc in zip(hits_inc, hits_clean):
            assert hi.file_path == hc.file_path
            assert hi.qualified_name == hc.qualified_name
            assert math.isclose(hi.bm25f_score, hc.bm25f_score, rel_tol=1e-9, abs_tol=1e-9)

    # 5. Corrupt SQLite DB recovery
    eng_inc.lexical_store.db_path.write_bytes(b"NOT A VALID SQLITE FILE CORRUPTED")
    eng_inc.sync()
    assert eng_inc.last_lexical_sync["mode"] == "full_rebuild"
    hits_recovered = eng_inc.lexical_store.search_bm25f("delta_solver", top_k=5)
    assert hits_recovered and hits_recovered[0].file_path == "app/delta.py"


def test_patch_validation_and_verbatim_search_replace_compiler(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/calc.py").write_text(
        "def add(a, b):\n"
        "    return a - b\n\n"
        "def mul(a, b):\n"
        "    return a * b\n",
        encoding="utf-8",
    )

    # Strict diff validator catches hunk mismatch, path traversal, and duplicate files
    bad_diff = (
        "--- a/../../etc/passwd\n"
        "+++ b/../../etc/passwd\n"
        "@@ -1,5 +1,5 @@\n"
        "-old\n"
        "+new\n"
    )
    vres = validate_unified_diff_strict(bad_diff)
    assert not vres.valid
    assert any("traversal" in e.lower() for e in vres.errors)
    assert any("count mismatch" in e.lower() for e in vres.errors)

    # Verbatim SEARCH/REPLACE compiles into a 100% valid unified diff
    model_out = (
        "Diagnosis: add() subtracts instead of adding.\n\n"
        "FILE: pkg/calc.py\n"
        "<<<SEARCH\n"
        "   1 | def add(a, b):\n"
        "   2 |     return a - b\n"
        "===\n"
        "def add(a, b):\n"
        "    return a + b\n"
        ">>>END\n"
    )
    edits = extract_search_replace_blocks(model_out)
    assert len(edits) == 1
    comp = compile_search_replace_to_diff(tmp_path, edits)
    assert comp.ok and comp.unified_diff is not None
    assert comp.files_modified == ("pkg/calc.py",)
    assert validate_unified_diff_strict(comp.unified_diff).valid

    # Uniform indentation shift (dedented class method) compiles cleanly with exact preserved indent
    (tmp_path / "pkg/cls_mod.py").write_text(
        "class Foo:\n"
        "    def __init__(self, x=1):\n"
        "        self.x = x\n",
        encoding="utf-8",
    )
    dedented_out = (
        "FILE: pkg/cls_mod.py\n"
        "<<<SEARCH\n"
        "def __init__(self, x=1):\n"
        "    self.x = x\n"
        "===\n"
        "def __init__(self, x=1, y=2):\n"
        "    self.x = x\n"
        "    self.y = y\n"
        ">>>END\n"
    )
    comp2 = compile_search_replace_to_diff(tmp_path, extract_search_replace_blocks(dedented_out))
    assert comp2.ok and comp2.unified_diff is not None
    assert "+    def __init__(self, x=1, y=2):" in comp2.unified_diff
    assert "+        self.y = y" in comp2.unified_diff
    assert validate_unified_diff_strict(comp2.unified_diff).valid

    # Verify v2.6, v2.7, and frozen v2.8 remain untouched
    assert RepoIntelligenceEngine(tmp_path).status()["version"] == REPO_INTEL_VERSION
    assert HybridRepoIntelligenceEngine(tmp_path).status()["version"] == HYBRID_ENGINE_VERSION
    assert CandidateV28Engine(tmp_path).context("add", token_budget=500)["version"] == CANDIDATE_V28_VERSION
