"""Step 2 & Phase 4 Tools: Multi-Query Repository Explorer (`repository_explorer.py`).

Reuses `V29DebugEngine` (frozen v2.9) and `DeltaRepoGraphStore` cleanly without duplication,
and adds the three coding-agent tools identified as missing in `mcp_server.py`:
1. `get_symbol_source(file_path, symbol_name)`: exact complete AST body of a function/method/class.
2. `read_file_lines(file_path, start_line, end_line)`: exact disk-verified verbatim line window.
3. `find_closest_anchor_lines(file_path, search_block)`: locates closest real disk lines when
   a model's SEARCH block fails verbatim match (used by Step 6 revision!).
4. Graph-backed caller, importer, and related-test discovery via SQLite store.
"""

from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.graph_model import EdgeKind
from graphlox.product.v29_debug import V29DebugEngine
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis


@dataclass
class ExplorationBundle:
    selected_files: list[str]
    related_test_files: list[str]
    graph_relationships: list[dict[str, Any]]
    symbol_blocks: list[dict[str, Any]]
    rendered_context: str
    tokens_used: int
    retrieval_calls: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected_files": list(self.selected_files),
            "related_test_files": list(self.related_test_files),
            "graph_relationships_count": len(self.graph_relationships),
            "symbol_blocks_count": len(self.symbol_blocks),
            "tokens_used": self.tokens_used,
            "retrieval_calls": self.retrieval_calls,
        }


class RepositoryExplorer:
    """GraphLox-backed multi-query code explorer & exact verbatim source fetcher."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir: Path | str | None = None,
        reuse_shared_lexical_if_present: bool = True,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._engine = V29DebugEngine(
            self._root,
            state_dir=state_dir,
            reuse_shared_lexical_if_present=reuse_shared_lexical_if_present,
        )
        self._tokenizer = TiktokenTokenizer()
        self.retrieval_calls = 0

    @property
    def engine(self) -> V29DebugEngine:
        return self._engine

    def _safe_file(self, rel_path: str) -> Path | None:
        clean = rel_path.strip().strip("`\"'")
        if clean.startswith(("a/", "b/")):
            clean = clean[2:]
        if not clean or clean.startswith(("/", "\\")) or ".." in Path(clean).parts:
            return None
        p = (self._root / clean).resolve()
        try:
            p.relative_to(self._root)
        except ValueError:
            return None
        return p if p.is_file() else None

    def read_file_lines(self, rel_path: str, start_line: int, end_line: int) -> str | None:
        """Return clean verbatim numbered source window from disk."""
        p = self._safe_file(rel_path)
        if p is None:
            return None
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            return None
        s = max(1, min(start_line, len(lines)))
        e = max(s, min(end_line, len(lines)))
        out = [f"FILE: {rel_path} | SOURCE (lines {s}-{e}):"]
        for ln in range(s, e + 1):
            out.append(f"{ln:4d} | {lines[ln - 1]}")
        return "\n".join(out)

    def get_symbol_source(
        self,
        rel_path: str,
        symbol_name: str,
        *,
        max_lines: int = 120,
        surrounding: int = 4,
    ) -> dict[str, Any] | None:
        """Fetch exact complete AST body of a function, method, or class (`Class.method` or `func`)."""
        p = self._safe_file(rel_path)
        if p is None:
            return None
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if not lines:
            return None
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return None

        parts = [x.strip() for x in symbol_name.split(".") if x.strip()]
        target_short = parts[-1].lower() if parts else ""
        target_cls = parts[-2].lower() if len(parts) >= 2 else None
        best_node: ast.AST | None = None

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if target_cls and node.name.lower() == target_cls:
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.lower() == target_short:
                            best_node = item
                            break
                    if best_node is not None:
                        break
                elif not target_cls and node.name.lower() == target_short:
                    best_node = node
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not target_cls and node.name.lower() == target_short:
                    if best_node is None:
                        best_node = node

        if best_node is None:
            return None

        s = max(1, getattr(best_node, "lineno", 1) - surrounding)
        e = min(len(lines), getattr(best_node, "end_lineno", s) + surrounding)
        # If it's a huge class (> max_lines), include class signature + __init__ + first methods cleanly
        if isinstance(best_node, ast.ClassDef) and (e - s + 1) > max_lines:
            init_m = next(
                (m for m in best_node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == "__init__"),
                None,
            )
            if init_m is not None:
                is_ = max(1, init_m.lineno - 2)
                ie = min(len(lines), getattr(init_m, "end_lineno", is_) + 4)
                rendered = self.read_file_lines(rel_path, best_node.lineno, min(len(lines), best_node.lineno + 3))
                init_txt = self.read_file_lines(rel_path, is_, min(ie, is_ + max_lines))
                comb = f"{rendered}\n{init_txt}"
                return {"file_path": rel_path, "symbol": symbol_name, "start_line": is_, "end_line": ie, "rendered": comb}
            e = min(len(lines), s + max_lines - 1)
        elif (e - s + 1) > max_lines:
            e = s + max_lines - 1

        rendered = self.read_file_lines(rel_path, s, e)
        if not rendered:
            return None
        return {"file_path": rel_path, "symbol": symbol_name, "start_line": s, "end_line": e, "rendered": rendered}

    def find_closest_anchor_lines(
        self, rel_path: str, failed_search_block: str, *, window_lines: int = 38
    ) -> str | None:
        """Locate the closest matching lines on disk for a failed SEARCH block (grounded Step 6 revision!)."""
        p = self._safe_file(rel_path)
        if p is None:
            return None
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            return None
        s_lines = [l.strip() for l in failed_search_block.splitlines() if l.strip()]
        if not s_lines:
            return self.read_file_lines(rel_path, 1, min(len(lines), window_lines))

        # Score every line by best SequenceMatcher ratio + token overlap against first 3 search lines
        anchors = s_lines[:3]
        best_idx = 0
        best_score = -1.0
        for i, raw_ln in enumerate(lines):
            st = raw_ln.strip()
            if not st:
                continue
            sc = max(difflib.SequenceMatcher(None, st, a).ratio() for a in anchors)
            if sc > best_score:
                best_score = sc
                best_idx = i
        half = window_lines // 2
        s = max(1, best_idx + 1 - half)
        e = min(len(lines), s + window_lines - 1)
        return self.read_file_lines(rel_path, s, e)

    def discover_related_tests_and_deps(self, file_paths: list[str]) -> tuple[list[str], list[dict[str, Any]]]:
        """Use lazy SQLite graph queries to find linked tests and cross-file dependencies."""
        tests: list[str] = []
        rels: list[dict[str, Any]] = []
        if not self._engine.store.is_sqlite_ready():
            return tests, rels
        try:
            for fp in file_paths[:5]:
                nodes = self._engine.store.query_nodes_by_file_lazy(fp)
                fnode = next((n for n in nodes if n.kind.value == "file"), None)
                if fnode is None:
                    continue
                for edge in self._engine.store.query_edges_for_node_lazy(fnode.node_id):
                    if edge.kind == EdgeKind.TESTS:
                        other_id = edge.source_id if edge.target_id == fnode.node_id else edge.target_id
                        onode = self._engine.store.get_node_lazy(other_id)
                        if onode and onode.file_path and onode.file_path not in tests:
                            tests.append(onode.file_path)
                    if len(rels) < 20:
                        rels.append({
                            "kind": edge.kind.value,
                            "source_file": edge.source_file,
                            "evidence": edge.evidence_type.value,
                        })
        except Exception:
            pass
        return tests[:5], rels

    def explore(
        self,
        issue_description: str,
        analysis: IssueAnalysis,
        *,
        token_budget: int = 2400,
    ) -> ExplorationBundle:
        """Execute multi-query GraphLox exploration + complete symbol expansion within *token_budget*."""
        if self._engine.store.exists():
            self._engine._get_file_hashes_cached()

        # Call 1: Primary GraphLox v2.9 retrieval
        self.retrieval_calls += 1
        primary = self._engine.context(issue_description, token_budget=int(token_budget * 0.72))
        selected_files: list[str] = list(primary.get("ranked_files") or primary["selected_files"])
        parts: list[str] = [primary["rendered_context"]] if primary["rendered_context"] else []
        used_tokens = primary["tokens_used"]
        sym_blocks: list[dict[str, Any]] = []

        # Call 2 (bounded): Follow-up GraphLox query if IssueAnalysis surfaced distinct symbols/files
        follow_terms = " ".join([*analysis.mentioned_files[:3], *analysis.mentioned_symbols[:5], *analysis.search_queries[:1]]).strip()
        if follow_terms and (token_budget - used_tokens) >= 450:
            self.retrieval_calls += 1
            secondary = self._engine.context(follow_terms, token_budget=min(900, token_budget - used_tokens))
            for fp in secondary.get("ranked_files") or secondary["selected_files"]:
                if fp not in selected_files:
                    selected_files.append(fp)
            # Append only genuinely new file blocks from secondary retrieval
            prim_files = set(primary["selected_files"])
            for blk in secondary["rendered_context"].split("\n---\n"):
                first = blk.splitlines()[0] if blk.splitlines() else ""
                if first.startswith("FILE: "):
                    bfp = first[len("FILE: "):].split(" ")[0].strip()
                    if bfp not in prim_files:
                        tok = self._tokenizer.count_tokens(blk) + 4
                        if used_tokens + tok <= token_budget:
                            parts.append(blk)
                            used_tokens += tok

        # Call 3 (bounded): Direct exact-file / exact-symbol lookup for explicitly mentioned hints
        candidate_files = list(dict.fromkeys([*analysis.mentioned_files, *selected_files[:3]]))
        for fp in candidate_files:
            if (token_budget - used_tokens) < 250:
                break
            for sym in analysis.mentioned_symbols[:6]:
                if (token_budget - used_tokens) < 250:
                    break
                blk = self.get_symbol_source(fp, sym, max_lines=70)
                if blk and blk["rendered"] not in "\n".join(parts):
                    tok = self._tokenizer.count_tokens(blk["rendered"]) + 4
                    if used_tokens + tok <= token_budget:
                        parts.append(blk["rendered"])
                        used_tokens += tok
                        sym_blocks.append(blk)
                        if fp not in selected_files:
                            selected_files.append(fp)

        rel_tests, rels = self.discover_related_tests_and_deps(selected_files)
        rendered = "\n---\n".join(p for p in parts if p.strip())
        exact_toks = self._tokenizer.count_tokens(rendered)
        return ExplorationBundle(
            selected_files=selected_files,
            related_test_files=rel_tests,
            graph_relationships=rels,
            symbol_blocks=sym_blocks,
            rendered_context=rendered,
            tokens_used=exact_toks,
            retrieval_calls=self.retrieval_calls,
        )
