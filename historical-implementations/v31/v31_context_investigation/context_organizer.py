"""Phase 4: Structured 5-Tier Context Organizer & Anti-Dilution Explorer (`context_organizer.py`).

Fixes three forensically verified context-handling defects observed in Frozen v3.0:
1. Secondary retrieval dilution: v3.0 split `token_budget` 0.72/0.28, which evicted the #3 ranked
   gold files on `matplotlib-24870` and `pytest-8399`. Here, primary retrieval preserves 100% of
   its ranking signal (`preserve_primary_budget=True`), and secondary discovery only fills gaps
   or replaces low-priority Tier 5 noise (docs/galleries/examples/vendored headers).
2. Inverted context placement: v3.0 appended expanded target symbol bodies at the VERY END after
   test files and unrelated modules (causing `sklearn-10297` to edit the docstring at position 0).
   Here, context is strictly ordered into 5 deterministic tiers:
     Tier 1: Complete target functions / methods FIRST (verbatim disk source).
     Tier 2: Relevant class definitions & module imports NEXT.
     Tier 3: Related implementation dependencies & callers NEXT.
     Tier 4: Related tests NEXT.
     Tier 5: Secondary documentation / examples / vendored files LAST.
3. Duplicate block waste & line-number echo: deduplicates overlapping file blocks and renders
   clean verbatim source with range headers (`FILE: path (lines S-E)`) without per-line `123 | `
   prefixes in Tier 1/2 blocks so the model copies SEARCH lines verbatim without prefix errors.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import (
    ExplorationBundle,
    RepositoryExplorer,
)

_LINE_PREFIX_RE = re.compile(r"^\s*\d+\s*\|\s?")

_TEST_PATH_HINTS = ("tests/", "testing/", "/test_", "_test.py")
_DOC_OR_NOISE_HINTS = (
    "docs/",
    "doc/",
    "galleries/",
    "examples/",
    "plot_types/",
    "extern/",
    "benchmarks/",
    ".md",
    ".rst",
    ".txt",
)


def classify_file_tier(rel_path: str) -> int:
    """Classify a repository file into base priority tier (3=impl, 4=test, 5=docs/examples/extern)."""
    low = rel_path.lower().replace("\\", "/")
    if any(h in low for h in _DOC_OR_NOISE_HINTS) or low.endswith((".h", ".hpp", ".c", ".cpp")):
        return 5
    if low.startswith("test_") or any(h in low for h in _TEST_PATH_HINTS):
        return 4
    return 3


def strip_line_number_prefixes(block: str) -> str:
    """Convert numbered source block (`123 | code`) into clean verbatim lines while keeping FILE header."""
    out: list[str] = []
    for ln in block.splitlines():
        if ln.startswith("FILE:"):
            out.append(ln)
        else:
            out.append(_LINE_PREFIX_RE.sub("", ln, count=1))
    return "\n".join(out)


@dataclass
class ContextTierBundle:
    """Structured 5-tier rendered context with exact per-tier token telemetry."""

    rendered_context: str
    tier_tokens: dict[str, int]
    tier_files: dict[str, list[str]]
    total_tokens: int
    selected_files: list[str]
    target_symbol_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier_tokens": dict(self.tier_tokens),
            "tier_files": {k: list(v) for k, v in self.tier_files.items()},
            "total_tokens": self.total_tokens,
            "selected_files": list(self.selected_files),
            "target_symbol_count": self.target_symbol_count,
        }


class FiveTierContextOrganizer:
    """Builds anti-dilution exploration bundles and 5-tier ordered implementation contexts."""

    def __init__(self, explorer: RepositoryExplorer) -> None:
        self._explorer = explorer
        self._root: Path = explorer._root
        self._tok = TiktokenTokenizer()

    def _read_verbatim_lines(self, rel_path: str, start_line: int, end_line: int) -> str | None:
        p = self._explorer._safe_file(rel_path)
        if p is None:
            return None
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            return None
        s = max(1, min(start_line, len(lines)))
        e = max(s, min(end_line, len(lines)))
        body = "\n".join(lines[s - 1 : e])
        return f"FILE: {rel_path} (lines {s}-{e})\n{body}"

    def extract_target_function_and_class_header(
        self,
        rel_path: str,
        symbol_name: str,
        *,
        max_fn_lines: int = 110,
    ) -> tuple[str | None, str | None]:
        """Return `(tier1_target_fn_verbatim, tier2_class_and_imports_verbatim)` from disk AST.

        If `symbol_name` is a class (e.g. `RidgeClassifierCV`), extracts its `__init__` + first
        short method for Tier 1 (skipping long 80-line docstrings that caused docstring traps in v3.0!)
        and places the class signature + module imports into Tier 2.
        """
        p = self._explorer._safe_file(rel_path)
        if p is None:
            return None, None
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if not lines:
            return None, None
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return None, None

        parts = [x.strip() for x in symbol_name.split(".") if x.strip()]
        target_short = parts[-1].lower() if parts else ""
        target_cls = parts[-2].lower() if len(parts) >= 2 else None

        found_node: ast.AST | None = None
        enclosing_cls: ast.ClassDef | None = None

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if target_cls and node.name.lower() == target_cls:
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.lower() == target_short:
                            found_node = item
                            enclosing_cls = node
                            break
                    if found_node is not None:
                        break
                elif not target_cls and node.name.lower() == target_short:
                    found_node = node
                    enclosing_cls = node
                elif not target_cls and found_node is None:
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.lower() == target_short:
                            found_node = item
                            enclosing_cls = node
                            break
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not target_cls and node.name.lower() == target_short and found_node is None:
                    found_node = node

        if found_node is None:
            return None, None

        # Tier 1: Complete target function/method body (or __init__ + methods if class is large)
        tier1_block: str | None = None
        if isinstance(found_node, ast.ClassDef):
            methods = [m for m in found_node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            init_m = next((m for m in methods if m.name == "__init__"), None)
            if init_m is not None:
                s = max(1, init_m.lineno - 2)
                e = min(len(lines), getattr(init_m, "end_lineno", s) + 3)
                # Also include immediate next short method (e.g. fit) if within max_fn_lines
                idx_init = methods.index(init_m)
                if idx_init + 1 < len(methods):
                    nxt_e = min(len(lines), getattr(methods[idx_init + 1], "end_lineno", e) + 2)
                    if (nxt_e - s + 1) <= max_fn_lines:
                        e = nxt_e
                tier1_block = self._read_verbatim_lines(rel_path, s, min(e, s + max_fn_lines - 1))
            else:
                s = max(1, found_node.lineno)
                e = min(len(lines), getattr(found_node, "end_lineno", s), s + max_fn_lines - 1)
                tier1_block = self._read_verbatim_lines(rel_path, s, e)
        else:
            s = max(1, getattr(found_node, "lineno", 1) - 3)
            e = min(len(lines), getattr(found_node, "end_lineno", s) + 3)
            if (e - s + 1) > max_fn_lines:
                e = s + max_fn_lines - 1
            tier1_block = self._read_verbatim_lines(rel_path, s, e)

        # Tier 2: Module imports (top import statements) + enclosing class header
        tier2_parts: list[str] = []
        import_lines: list[str] = []
        for stmt in tree.body[:40]:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                ls = getattr(stmt, "lineno", 1)
                le = getattr(stmt, "end_lineno", ls)
                import_lines.extend(lines[ls - 1 : le])
            if len(import_lines) >= 18:
                break
        if import_lines:
            tier2_parts.append(f"FILE: {rel_path} (imports)\n" + "\n".join(import_lines[:18]))
        if enclosing_cls is not None:
            cs = enclosing_cls.lineno
            ce = min(len(lines), cs + 4)
            tier2_parts.append(self._read_verbatim_lines(rel_path, cs, ce) or "")
        tier2_block = "\n".join(p for p in tier2_parts if p.strip()) or None
        return tier1_block, tier2_block

    def explore_without_dilution(
        self,
        issue_description: str,
        analysis: IssueAnalysis,
        *,
        token_budget: int = 2000,
        preserve_primary_budget: bool = True,
    ) -> ExplorationBundle:
        """Explore repository while preventing secondary retrieval from evicting primary gold files."""
        if not preserve_primary_budget:
            return self._explorer.explore(issue_description, analysis, token_budget=token_budget)

        if self._explorer.engine.store.exists():
            self._explorer.engine._get_file_hashes_cached()

        # Call 1: Full primary GraphLox v2.9 retrieval at 100% of token_budget!
        self._explorer.retrieval_calls += 1
        primary = self._explorer.engine.context(issue_description, token_budget=token_budget)
        prim_blocks: list[tuple[str, str, int]] = []  # (file_path, block_text, tier)
        selected_files: list[str] = list(primary.get("ranked_files") or primary["selected_files"])
        for blk in primary["rendered_context"].split("\n---\n"):
            if not blk.strip():
                continue
            first = blk.splitlines()[0]
            fp = first[len("FILE: ") :].split(" ")[0].strip() if first.startswith("FILE: ") else ""
            prim_blocks.append((fp, blk, classify_file_tier(fp)))

        # Call 2 (bounded gap-filler): Only add genuinely new Python impl files from follow_terms
        # if budget has slack OR by displacing Tier 5 noise (docs/galleries/extern/C headers)!
        follow_terms = " ".join(
            [*analysis.mentioned_files[:3], *analysis.mentioned_symbols[:5], *analysis.search_queries[:1]]
        ).strip()
        if follow_terms:
            self._explorer.retrieval_calls += 1
            secondary = self._explorer.engine.context(follow_terms, token_budget=min(900, token_budget))
            existing_fps = {fp for fp, _, _ in prim_blocks if fp}
            for blk in secondary["rendered_context"].split("\n---\n"):
                if not blk.strip():
                    continue
                first = blk.splitlines()[0]
                if not first.startswith("FILE: "):
                    continue
                bfp = first[len("FILE: ") :].split(" ")[0].strip()
                btier = classify_file_tier(bfp)
                if bfp in existing_fps or btier >= 5:
                    continue
                cur_toks = sum(self._tok.count_tokens(b) + 4 for _, b, _ in prim_blocks)
                btok = self._tok.count_tokens(blk) + 4
                # If over budget, drop lowest-priority Tier 5 noise first (NEVER drop Tier 3 impl!)
                while cur_toks + btok > token_budget:
                    t5_idx = next((i for i in range(len(prim_blocks) - 1, -1, -1) if prim_blocks[i][2] == 5), None)
                    if t5_idx is None:
                        break
                    removed_fp, removed_blk, _ = prim_blocks.pop(t5_idx)
                    cur_toks -= self._tok.count_tokens(removed_blk) + 4
                    if removed_fp in selected_files:
                        selected_files.remove(removed_fp)
                if cur_toks + btok <= token_budget:
                    prim_blocks.append((bfp, blk, btier))
                    existing_fps.add(bfp)
                    if bfp not in selected_files:
                        selected_files.append(bfp)

        # Sort blocks by tier (3 impl -> 4 tests -> 5 docs/noise) preserving within-tier relevance order
        prim_blocks.sort(key=lambda item: item[2])
        rendered = "\n---\n".join(b for _, b, _ in prim_blocks)
        rel_tests, rels = self._explorer.discover_related_tests_and_deps(selected_files)
        return ExplorationBundle(
            selected_files=selected_files,
            related_test_files=rel_tests,
            graph_relationships=rels,
            symbol_blocks=[],
            rendered_context=rendered,
            tokens_used=self._tok.count_tokens(rendered),
            retrieval_calls=self._explorer.retrieval_calls,
        )

    def organize_5tier_context(
        self,
        *,
        bundle: ExplorationBundle,
        target_files: list[str],
        target_symbols: list[str],
        total_budget: int = 2850,
        strip_prefixes: bool = True,
    ) -> ContextTierBundle:
        """Assemble strict 5-tier context:
        Tier 1: Complete target functions/methods FIRST
        Tier 2: Relevant class definitions & module imports NEXT
        Tier 3: Related implementation dependencies & callers NEXT
        Tier 4: Related tests NEXT
        Tier 5: Secondary documentation/examples/headers LAST
        """
        tier_blocks: dict[str, list[tuple[str, str]]] = {
            "tier1_target_functions": [],
            "tier2_class_and_imports": [],
            "tier3_dependencies_and_impl": [],
            "tier4_related_tests": [],
            "tier5_docs_and_secondary": [],
        }
        seen_signatures: set[str] = set()
        used_tokens = 0
        t1_files: set[str] = set()

        def _try_add(tier_key: str, fp: str, text: str, max_tier_budget: int | None = None) -> bool:
            nonlocal used_tokens
            norm = text.strip()
            if not norm:
                return False
            sig = norm[:220]
            if sig in seen_signatures:
                return False
            t = self._tok.count_tokens(norm) + 8
            if used_tokens + t > total_budget:
                return False
            if max_tier_budget is not None:
                cur_t = sum(self._tok.count_tokens(x) + 8 for _, x in tier_blocks[tier_key])
                if cur_t + t > max_tier_budget:
                    return False
            tier_blocks[tier_key].append((fp, norm))
            seen_signatures.add(sig)
            used_tokens += t
            return True

        # --- TIER 1 & TIER 2: Target functions FIRST, class def & imports NEXT ---
        candidate_files = list(dict.fromkeys([*target_files, *bundle.selected_files[:3]]))
        tier2_candidates: list[tuple[str, str]] = []
        tier1_cap = int(total_budget * 0.55)
        for fp in candidate_files:
            if classify_file_tier(fp) >= 4:
                continue
            for sym in target_symbols[:6]:
                t1, t2 = self.extract_target_function_and_class_header(fp, sym, max_fn_lines=115)
                if t1 and _try_add("tier1_target_functions", fp, t1, max_tier_budget=tier1_cap):
                    t1_files.add(fp)
                if t2:
                    tier2_candidates.append((fp, t2))

        tier2_cap = int(total_budget * 0.18)
        for fp, t2 in tier2_candidates:
            _try_add("tier2_class_and_imports", fp, t2, max_tier_budget=tier2_cap)

        # --- TIER 3 / 4 / 5: Partition retrieved exploration blocks cleanly ---
        # Prioritize target files first within Tier 3, then other impl files, then tests, then docs
        raw_blocks: list[tuple[int, int, str, str]] = []
        for idx, blk in enumerate(bundle.rendered_context.split("\n---\n")):
            if not blk.strip():
                continue
            first = blk.splitlines()[0]
            fp = first[len("FILE: ") :].split(" ")[0].strip() if first.startswith("FILE: ") else ""
            base_tier = classify_file_tier(fp)
            is_target = 0 if fp in target_files else 1
            clean_blk = strip_line_number_prefixes(blk) if strip_prefixes else blk
            raw_blocks.append((base_tier, is_target, fp, clean_blk))

        raw_blocks.sort(key=lambda x: (x[0], x[1]))

        for base_tier, _, fp, clean_blk in raw_blocks:
            # Skip duplicate full block if Tier 1 already captured the exact same lines verbatim
            body_lines = [l.strip() for l in clean_blk.splitlines()[1:6] if l.strip()]
            if body_lines and fp in t1_files:
                t1_joined = "\n".join(x for f2, x in tier_blocks["tier1_target_functions"] if f2 == fp)
                if all(bl in t1_joined for bl in body_lines[:3]):
                    continue
            if base_tier == 3:
                _try_add("tier3_dependencies_and_impl", fp, clean_blk)
            elif base_tier == 4:
                _try_add("tier4_related_tests", fp, clean_blk)
            else:
                _try_add("tier5_docs_and_secondary", fp, clean_blk)

        # Render in strict 1 -> 2 -> 3 -> 4 -> 5 order
        headings = [
            ("tier1_target_functions", "### [TIER 1] Complete Target Functions / Methods (Primary Edit Targets)"),
            ("tier2_class_and_imports", "### [TIER 2] Enclosing Class Definitions & Module Imports"),
            ("tier3_dependencies_and_impl", "### [TIER 3] Related Implementation Dependencies & Callers"),
            ("tier4_related_tests", "### [TIER 4] Related Tests"),
            ("tier5_docs_and_secondary", "### [TIER 5] Secondary Documentation & Reference Files"),
        ]
        sections: list[str] = []
        tier_tokens: dict[str, int] = {}
        tier_files: dict[str, list[str]] = {}
        all_files: list[str] = []
        for key, heading in headings:
            items = tier_blocks[key]
            tier_files[key] = list(dict.fromkeys(fp for fp, _ in items if fp))
            for fp in tier_files[key]:
                if fp not in all_files:
                    all_files.append(fp)
            if items:
                sec = heading + "\n" + "\n---\n".join(txt for _, txt in items)
                sections.append(sec)
                tier_tokens[key] = self._tok.count_tokens(sec)
            else:
                tier_tokens[key] = 0

        rendered = "\n\n".join(sections)
        return ContextTierBundle(
            rendered_context=rendered,
            tier_tokens=tier_tokens,
            tier_files=tier_files,
            total_tokens=self._tok.count_tokens(rendered),
            selected_files=all_files,
            target_symbol_count=len(tier_blocks["tier1_target_functions"]),
        )
