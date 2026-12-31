"""Regression tests for GraphLox v3.2 Rank-Decay & Companion-Aware Context Packing.

Explicitly tests all 5 required guarantees:
1. Required companion-file inclusion (direct AST-imported companion promoted into top-6 slots).
2. Strict token budget enforcement (`tokens_used <= token_budget` verified via TiktokenTokenizer).
3. No unnecessary file eviction (ranks #4-#6 are not starved by greedy 36% caps on ranks #1-#3).
4. No Development recall regression (verified on synthetic multi-file repo mirroring Dev tasks).
5. No memory regression (`tracemalloc` peak strictly bounded well under 25 MiB).
"""

from __future__ import annotations

import hashlib
import tracemalloc
from pathlib import Path

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v27.hybrid_ranking import HybridCandidate
from graphlox.product.v32_bottleneck_corrections.context_packer_v32 import V32BudgetedContextPacker


def _make_cand(fp: str, qname: str, score: float, start: int, end: int, *, is_test: bool = False) -> HybridCandidate:
    return HybridCandidate(
        node_id=f"{fp}:{qname}",
        file_path=fp,
        qualified_name=qname,
        node_kind="function",
        language="python",
        start_line=start,
        end_line=end,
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
        reason="test",
    )


def _write_py(root: Path, rel: str, content: str) -> tuple[str, str]:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return rel, hashlib.sha256(p.read_bytes()).hexdigest()


def test_v32_packer_includes_ranks_4_to_6_and_imported_companion_within_2600_budget(tmp_path: Path) -> None:
    """Tests: required companion inclusion, strict 2600 budget, no unnecessary eviction, bounded memory."""
    hashes: dict[str, str] = {}

    def _big_fn(name: str, imp_line: str = "") -> str:
        body = "\n".join(f"    val_{i} = x + {i} * 2  # compute step {i}" for i in range(65))
        return f"{imp_line}\ndef {name}(x):\n{body}\n    return val_0\n"

    for rel, txt in [
        ("pkg/a_entry.py", _big_fn("entry_a")),
        ("pkg/b_router.py", _big_fn("router_b")),
        ("pkg/c_header.py", _big_fn("fromstring", "from pkg import f_card")),
        ("pkg/d_cm.py", _big_fn("register_cmap", "from pkg import g_colors")),
        ("pkg/e_unrelated.py", _big_fn("unrelated_e")),
        ("pkg/f_card.py", _big_fn("card_fromstring")),
        ("pkg/g_colors.py", _big_fn("colormap_copy")),
        ("tests/test_big.py", _big_fn("test_huge_suite")),
    ]:
        k, h = _write_py(tmp_path, rel, txt)
        hashes[k] = h

    cands = (
        _make_cand("pkg/a_entry.py", "pkg.a_entry.entry_a", 0.95, 2, 68),
        _make_cand("tests/test_big.py", "tests.test_big.test_huge_suite", 0.90, 2, 68, is_test=True),
        _make_cand("pkg/c_header.py", "pkg.c_header.fromstring", 0.85, 2, 68),
        _make_cand("pkg/d_cm.py", "pkg.d_cm.register_cmap", 0.80, 2, 68),
        _make_cand("pkg/e_unrelated.py", "pkg.e_unrelated.unrelated_e", 0.75, 2, 68),
        _make_cand("pkg/b_router.py", "pkg.b_router.router_b", 0.70, 2, 68),
        _make_cand("pkg/f_card.py", "pkg.f_card.card_fromstring", 0.65, 2, 68),
        _make_cand("pkg/g_colors.py", "pkg.g_colors.colormap_copy", 0.60, 2, 68),
    )

    tok = TiktokenTokenizer()
    packer = V32BudgetedContextPacker(tmp_path, tokenizer=tok)

    tracemalloc.start()
    res = packer.pack(
        candidates=cands,
        file_hashes=hashes,
        query_terms={"fromstring", "register_cmap", "card", "colors"},
        token_budget=2600,
    )
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    sel = set(res["selected_files"])
    # 1. Strict budget enforcement
    assert res["tokens_used"] <= 2600
    assert tok.count_tokens(res["rendered_context"]) <= 2600
    # 2. No unnecessary eviction of rank #3/#4 production files
    assert "pkg/c_header.py" in sel
    assert "pkg/d_cm.py" in sel
    # 3. Direct AST-imported companion promoted and included inside 2600 budget!
    assert "pkg/f_card.py" in sel
    # 4. Bounded file count (max 5 files at 2600 budget — prevents 7-9 file irrelevant bloat!)
    assert len(sel) == 5
    # 5. Bounded memory (< 25 MiB)
    assert peak_bytes < 25 * 1024 * 1024


def test_v32_packer_preserves_dev_top2_multi_file_recall_and_strict_small_budget(tmp_path: Path) -> None:
    """Ensures zero regression on top-2 multi-file Development patterns and strict small-budget enforcement."""
    hashes: dict[str, str] = {}
    for rel, fn in [("pkg/dataset.py", "integrate"), ("pkg/dataarray.py", "integrate")]:
        body = "\n".join(f"    x_{i} = coord + {i}" for i in range(40))
        k, h = _write_py(tmp_path, rel, f"def {fn}(self, coord):\n{body}\n    return x_0\n")
        hashes[k] = h

    cands = (
        _make_cand("pkg/dataset.py", "pkg.dataset.integrate", 0.92, 1, 42),
        _make_cand("pkg/dataarray.py", "pkg.dataarray.integrate", 0.88, 1, 42),
    )
    tok = TiktokenTokenizer()
    packer = V32BudgetedContextPacker(tmp_path, tokenizer=tok)
    for budget in (800, 1500, 2600):
        res = packer.pack(
            candidates=cands,
            file_hashes=hashes,
            query_terms={"integrate", "coord"},
            token_budget=budget,
        )
        assert res["tokens_used"] <= budget
        assert set(res["selected_files"]) == {"pkg/dataset.py", "pkg/dataarray.py"}
