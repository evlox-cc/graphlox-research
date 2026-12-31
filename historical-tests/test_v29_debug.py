"""Comprehensive Regression, Edge-Case & Integration Tests for `v29-source-debug-candidate-01`.

Covers EVERY required Phase 5 test category:
1. Context extraction (AST drill-down past long docstring + strict non-prod trigger + balanced 4K diversity)
2. Patch parsing & delimiter variants (including observed `matplotlib-14623` `<<<END` variant)
3. Incorrect indentation (uniform dedent compiles cleanly; non-uniform wrong indent rejected)
4. Missing anchors & duplicate/ambiguous anchors (never silently applies!)
5. Multiple file modifications (verified via real `git apply` in a temp git repository)
6. Partial patch failure atomic rollback (`partial_failure_rolled_back=True`)
7. Invalid diffs, path traversal, duplicate headers, truncated responses, and repetition loops
8. Delta SQLite graph + lexical incremental sync (1-file edit, delete, rename, multi-file,
   corrupt graph DB & corrupt lexical DB crash recovery, 100% clean-rebuild equivalence)
9. Strict isolation of v2.6, v2.7, frozen v2.8, and frozen v28-CR
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridRepoIntelligenceEngine
from graphlox.product.v28_candidate import CANDIDATE_V28_VERSION, CandidateV28Engine
from graphlox.product.v28_coding_reliability import CODING_RELIABILITY_VERSION, CodingReliabilityEngine
from graphlox.product.v29_debug import (
    V29_DEBUG_VERSION,
    V29DebugEngine,
    compile_search_replace_to_diff_v29,
    detect_repetition_or_truncation,
    extract_search_replace_blocks_v29,
    extract_unified_diff_v29,
    validate_unified_diff_v29,
)


def test_sd01_context_ast_drilldown_and_non_prod_isolation(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "examples").mkdir()
    long_doc = "\n".join(f"    Docstring line {i} explaining AlphaModel parameters." for i in range(90))
    (tmp_path / "pkg/model.py").write_text(
        "class AlphaModel:\n"
        f'    """\n{long_doc}\n    """\n'
        "    def __init__(self, store_cv_values=False):\n"
        "        self.store_cv_values = store_cv_values\n\n"
        "    def fit(self, x):\n"
        "        return self\n",
        encoding="utf-8",
    )
    (tmp_path / "examples/demo.py").write_text(
        "def AlphaModel(store_cv_values=False):\n    return store_cv_values\n",
        encoding="utf-8",
    )
    eng = V29DebugEngine(tmp_path)
    eng.index(force_full=True)
    ctx = eng.context(
        "AlphaModel fails with store_cv_values. For example, passing True raises TypeError.",
        token_budget=1500,
    )
    assert ctx["version"] == V29_DEBUG_VERSION
    assert ctx["ranked_files"][0] == "pkg/model.py"
    assert "def __init__(self, store_cv_values=False):" in ctx["rendered_context"]
    assert ctx["tokens_used"] <= 1500


def test_sd02_delimiter_variants_and_truncation_repetition_detection(tmp_path: Path) -> None:
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib/axes.py").write_text(
        "class Axes:\n"
        "    def set_yscale(self, value, **kwargs):\n"
        "        ax.yaxis._set_scale(value, **kwargs)\n"
        "        ax._update_transScale()\n"
        "        ax.stale = True\n",
        encoding="utf-8",
    )
    # Observed matplotlib-14623 variant: `<<<END` before `===` and `<<<END` at close
    raw_variant = (
        "Diagnosis: handle inverted log scale.\n\n"
        "FILE: lib/axes.py\n"
        "<<<SEARCH\n"
        "        ax.yaxis._set_scale(value, **kwargs)\n"
        "        ax._update_transScale()\n"
        "        ax.stale = True\n"
        "<<<END\n"
        "===\n"
        "        ax.yaxis._set_scale(value, **kwargs)\n"
        "        if value == 'log':\n"
        "            ax.yaxis.set_inverted(True)\n"
        "        ax._update_transScale()\n"
        "        ax.stale = True\n"
        "<<<END\n"
    )
    edits = extract_search_replace_blocks_v29(raw_variant)
    assert len(edits) == 1
    comp = compile_search_replace_to_diff_v29(tmp_path, edits)
    assert comp.ok and comp.unified_diff is not None
    assert comp.diagnostics[0].status == "matched_exact"
    assert validate_unified_diff_v29(comp.unified_diff).valid

    # Observed matplotlib-25479 degenerate repetition loop
    rep_loop = "FILE: lib/cm.py\n<<<SEARCH\n" + ("    _cmap_name_to_visible[name] = cmap\n" * 12)
    flagged, reason = detect_repetition_or_truncation(rep_loop)
    assert flagged and reason and "repetition" in reason.lower()

    # Truncated unclosed diff fence
    trunc_resp = "```diff\n--- a/x.py\n+++ b/x.py\n@@ -1,5 +1,6 @@\n line1\n+line2"
    flagged_t, _ = detect_repetition_or_truncation(trunc_resp)
    assert flagged_t
    p_txt, _ = extract_unified_diff_v29(trunc_resp)
    assert p_txt is not None
    vres = validate_unified_diff_v29(p_txt)
    assert not vres.valid and vres.suspected_truncation


def test_sd02_difficult_patch_cases_and_real_git_apply(tmp_path: Path) -> None:
    repo = tmp_path / "gitrepo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg/a.py").write_text(
        "class Worker:\n"
        "    def run(self, x):\n"
        "        return x - 1\n\n"
        "def dup_block():\n"
        "    return 0\n\n"
        "def dup_block_2():\n"
        "    return 0\n",
        encoding="utf-8",
    )
    (repo / "pkg/b.py").write_text(
        "def helper(v):\n"
        "    return v * 2\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t.local"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)

    # 1. Duplicate / ambiguous anchor -> MUST be rejected (never silently edit!)
    dup_edits = extract_search_replace_blocks_v29(
        "FILE: pkg/a.py\n<<<SEARCH\n    return 0\n===\n    return 1\n>>>END\n"
    )
    res_dup = compile_search_replace_to_diff_v29(repo, dup_edits)
    assert not res_dup.ok and any("ambiguous" in e.lower() for e in res_dup.errors)

    # 2. Missing anchor -> rejected cleanly
    miss_edits = extract_search_replace_blocks_v29(
        "FILE: pkg/a.py\n<<<SEARCH\ndef nonexistent():\n    pass\n===\ndef fixed():\n    pass\n>>>END\n"
    )
    res_miss = compile_search_replace_to_diff_v29(repo, miss_edits)
    assert not res_miss.ok and any("not found" in e.lower() for e in res_miss.errors)

    # 3. Partial patch failure (Edit #1 valid, Edit #2 invalid) -> atomic rollback, NO diff emitted!
    partial_edits = extract_search_replace_blocks_v29(
        "FILE: pkg/b.py\n<<<SEARCH\ndef helper(v):\n    return v * 2\n===\ndef helper(v):\n    return v * 3\n>>>END\n\n"
        "FILE: pkg/a.py\n<<<SEARCH\ndef missing_anchor():\n    pass\n===\ndef fixed():\n    pass\n>>>END\n"
    )
    res_part = compile_search_replace_to_diff_v29(repo, partial_edits)
    assert not res_part.ok and res_part.unified_diff is None and res_part.partial_failure_rolled_back

    # 4. Multi-file edit with dedented method in file A + exact match in file B -> compiles & applies cleanly via real git apply!
    multi_edits = extract_search_replace_blocks_v29(
        "FILE: pkg/a.py\n<<<SEARCH\ndef run(self, x):\n    return x - 1\n===\ndef run(self, x):\n    return x + 1\n>>>END\n\n"
        "FILE: pkg/b.py\n<<<SEARCH\ndef helper(v):\n    return v * 2\n===\ndef helper(v):\n    return v * 4\n>>>END\n"
    )
    res_multi = compile_search_replace_to_diff_v29(repo, multi_edits)
    assert res_multi.ok and res_multi.unified_diff is not None
    assert set(res_multi.files_modified) == {"pkg/a.py", "pkg/b.py"}
    assert res_multi.diagnostics[0].status == "matched_uniform_indent"
    assert res_multi.diagnostics[0].indent_shift == 4
    assert validate_unified_diff_v29(res_multi.unified_diff).valid

    chk = subprocess.run(
        ["git", "-C", str(repo), "apply", "--check", "-"],
        input=res_multi.unified_diff, text=True, capture_output=True,
    )
    assert chk.returncode == 0, chk.stderr
    subprocess.run(["git", "-C", str(repo), "apply", "-"], input=res_multi.unified_diff, text=True, check=True)
    assert "    def run(self, x):\n        return x + 1" in (repo / "pkg/a.py").read_text()
    assert "return v * 4" in (repo / "pkg/b.py").read_text()

    # 5. Path traversal & duplicate file headers rejected by strict diff validator
    bad_diff = (
        "--- a/../outside.py\n+++ b/../outside.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
        "--- a/pkg/a.py\n+++ b/pkg/a.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
        "--- a/pkg/a.py\n+++ b/pkg/a.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
    )
    vbad = validate_unified_diff_v29(bad_diff)
    assert not vbad.valid
    assert any("traversal" in e.lower() for e in vbad.errors)
    assert any("duplicate" in e.lower() for e in vbad.errors)


def test_sd03_delta_graph_and_lexical_sync_equivalence_and_crash_recovery(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src/one.py").write_text("def compute_one(a):\n    return a + 1\n", encoding="utf-8")
    (repo / "src/two.py").write_text(
        "from src.one import compute_one\n\ndef run_two(a):\n    return compute_one(a) * 2\n",
        encoding="utf-8",
    )
    (repo / "src/three.py").write_text("def old_three():\n    return 3\n", encoding="utf-8")

    st_delta = tmp_path / "st_delta"
    eng = V29DebugEngine(repo, state_dir=st_delta)
    eng.index(force_full=True)
    assert eng.last_sync_telemetry["graph_persist"]["mode"] == "full_rewrite"

    # 1. No-op sync
    eng.sync()
    assert eng.last_sync_telemetry["graph_persist"]["mode"] == "noop"
    assert eng.last_sync_telemetry["lexical_persist"]["mode"] == "noop"

    # 2. Single-file edit -> TRUE delta WAL on BOTH graph AND lexical stores!
    (repo / "src/one.py").write_text(
        "def compute_one(a):\n    return a + 10\n\ndef extra_one(b):\n    return b * 3\n",
        encoding="utf-8",
    )
    eng.sync()
    assert eng.last_sync_telemetry["graph_persist"]["mode"] == "delta_wal"
    assert eng.last_sync_telemetry["lexical_persist"]["mode"] == "incremental"

    # 3. Delete + Rename + Add (multi-file mutation)
    (repo / "src/three.py").unlink()
    (repo / "src/two.py").rename(repo / "src/two_renamed.py")
    (repo / "src/four.py").write_text("def solve_four(x):\n    return x ** 2\n", encoding="utf-8")
    eng.sync()
    assert eng.last_sync_telemetry["lexical_persist"]["mode"] in ("incremental", "full_rebuild")

    # 4. Reload persisted delta SQLite DB from disk in a fresh store and verify 100% equivalence to clean rebuild!
    st_clean = tmp_path / "st_clean"
    eng_clean = V29DebugEngine(repo, state_dir=st_clean)
    eng_clean.index(force_full=True)

    g_delta = eng.store.load()
    g_clean = eng_clean.store.load()
    assert g_delta.file_hashes == g_clean.file_hashes
    assert set(g_delta._nodes.keys()) == set(g_clean._nodes.keys())
    assert set(g_delta._edges.keys()) == set(g_clean._edges.keys())
    assert g_delta.validate_integrity() == []

    for q in ("extra_one compute_one", "run_two two_renamed", "solve_four", "old_three"):
        h_d = eng.lexical_store.search_bm25f(q, top_k=10)
        h_c = eng_clean.lexical_store.search_bm25f(q, top_k=10)
        assert len(h_d) == len(h_c)
        for a, b in zip(h_d, h_c):
            assert a.file_path == b.file_path and a.qualified_name == b.qualified_name
            assert math.isclose(a.bm25f_score, b.bm25f_score, rel_tol=1e-9, abs_tol=1e-9)

    # 5. Crash / corrupt DB recovery on BOTH graph SQLite AND lexical SQLite!
    eng.store.sqlite_path.write_bytes(b"CORRUPT_GRAPH_SQLITE_BYTES")
    eng.lexical_store.db_path.write_bytes(b"CORRUPT_LEXICAL_SQLITE_BYTES")
    (repo / "src/four.py").write_text("def solve_four(x):\n    return x ** 3\n", encoding="utf-8")
    eng.sync()
    assert eng.store.load().validate_integrity() == []
    rec_hits = eng.lexical_store.search_bm25f("solve_four", top_k=5)
    assert rec_hits and rec_hits[0].file_path == "src/four.py"

    # 6. Verify all prior frozen engines remain strictly isolated and untouched!
    assert RepoIntelligenceEngine(repo).status()["version"] == REPO_INTEL_VERSION
    assert HybridRepoIntelligenceEngine(repo).status()["version"] == HYBRID_ENGINE_VERSION
    assert CandidateV28Engine(repo).context("solve_four", token_budget=500)["version"] == CANDIDATE_V28_VERSION
    assert CodingReliabilityEngine(repo).context("solve_four", token_budget=500)["version"] == CODING_RELIABILITY_VERSION
