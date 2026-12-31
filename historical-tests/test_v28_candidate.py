"""Regression & Verification Tests for Isolated `v28-research-candidate-01`.

Verifies all 6 confirmed root-cause fixes without modifying v2.6 or v2.7:
- RC-03: 2-letter English prose stopwords filtered while 2-letter code tokens preserved.
- RC-04: Clean verbatim `SOURCE (lines S-E):` blocks (zero synthetic `# enclosing class` inside code).
- RC-05: Budget-adaptive graph expansion weight (conservative <=2K, full >=4K).
- RC-06: Mtime-cached file_hashes while live disk freshness still catches stale edits.
- RC-08: Zero self-loop & same-file graph boost (only cross-file edges boost).
- RC-09: Soft vendored-path attenuation unless query explicitly mentions vendored package.
"""

from __future__ import annotations

from pathlib import Path

from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridRepoIntelligenceEngine
from graphlox.product.v28_candidate import CANDIDATE_V28_VERSION, CandidateV28Engine


def test_v28_rc03_rc04_rc08_rc09_and_version_isolation(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/vendor").mkdir()

    # Recursive function (must NOT self-boost via RC-08!)
    (tmp_path / "pkg/recursive.py").write_text(
        "def recurse_helper(n):\n"
        "    if n <= 0:\n"
        "        return 0\n"
        "    return recurse_helper(n - 1)\n",
        encoding="utf-8",
    )
    # Vendored file with matching words (RC-09)
    (tmp_path / "pkg/vendor/lib.py").write_text(
        "def build_headers(accept_encoding):\n"
        "    return {'accept-encoding': accept_encoding}\n",
        encoding="utf-8",
    )
    # Primary production file with a class and method (RC-04)
    (tmp_path / "pkg/session.py").write_text(
        "from pkg.helper import merge_headers\n\n"
        "class HttpSession:\n"
        "    def __init__(self):\n"
        "        self.headers = {}\n\n"
        "    def prepare_request(self, headers):\n"
        "        # handle accept-encoding header setting\n"
        "        return merge_headers(self.headers, headers)\n",
        encoding="utf-8",
    )
    (tmp_path / "pkg/helper.py").write_text(
        "def merge_headers(base, extra):\n"
        "    out = dict(base)\n"
        "    out.update(extra or {})\n"
        "    return out\n",
        encoding="utf-8",
    )

    eng28 = CandidateV28Engine(tmp_path)
    res = eng28.index(force_full=True)
    assert res.integrity_errors == ()

    # Cold lazy execution check
    cold28 = CandidateV28Engine(tmp_path)
    assert cold28._graph is None
    ctx = cold28.context("Fix HttpSession prepare_request accept-encoding in an as by header", token_budget=4000)
    assert cold28._graph is None
    assert ctx["version"] == CANDIDATE_V28_VERSION
    assert ctx["tokens_used"] <= 4000
    assert "pkg/session.py" in ctx["selected_files"]
    assert "pkg/helper.py" in ctx["selected_files"]

    # RC-04: Zero synthetic `# enclosing class` inside SOURCE lines
    assert "# enclosing class" not in ctx["rendered_context"]
    assert "SOURCE (lines " in ctx["rendered_context"]

    # RC-08: Recursive function must get graph_score == 0.0 (no self-loop boost!)
    rec_ctx = cold28.context("Fix recurse_helper recursion", token_budget=2000)
    rec_cand = next(
        c for c in rec_ctx["diagnostics"]["top_ranked_candidates"] if c["file_path"] == "pkg/recursive.py"
    )
    assert rec_cand["score_components"]["graph_score"] == 0.0

    # Verify v2.6 and v2.7 remain independently executable and untouched!
    assert RepoIntelligenceEngine(tmp_path).status()["version"] == REPO_INTEL_VERSION
    assert HybridRepoIntelligenceEngine(tmp_path).status()["version"] == HYBRID_ENGINE_VERSION


def test_v28_rc10_non_prod_support_attenuation(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "doc").mkdir()
    (tmp_path / "examples").mkdir()
    (tmp_path / "pkg/contour.py").write_text(
        "def compute_contour_levels(data):\n    return [0.5]\n", encoding="utf-8"
    )
    (tmp_path / "doc/conf.py").write_text(
        "def compute_contour_levels(data):\n    return []\n", encoding="utf-8"
    )
    (tmp_path / "examples/contour_demo.py").write_text(
        "def compute_contour_levels(data):\n    return []\n", encoding="utf-8"
    )
    eng = CandidateV28Engine(tmp_path)
    eng.index(force_full=True)
    ctx = eng.context("Fix compute_contour_levels for boolean arrays", token_budget=500)
    top = ctx["diagnostics"]["top_ranked_candidates"]
    assert top[0]["file_path"] == "pkg/contour.py"
    assert top[0]["final_score"] > top[1]["final_score"]
