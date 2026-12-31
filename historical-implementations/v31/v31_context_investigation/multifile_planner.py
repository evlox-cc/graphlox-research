"""Phase 5: Multi-File Reasoning, Dependency Mapping & Completeness Verifier (`multifile_planner.py`).

Addresses the forensically verified single-file planning bias in Frozen v3.0 (8/10 tasks are
multi-file tasks, yet v3.0 planned only 1 file on 9/10 tasks):
1. Deterministically extracts a source-verified dependency & sibling-file map from the GraphLox
   SQLite graph (`IMPORTS`, `CALLS`, `INHERITS`, `TESTS`) and retrieved files.
2. Requires structured cross-file JSON plans (`affected_files`, `dependency_map`,
   `per_file_changes`, `targeted_tests`, `root_cause`, `risks`).
3. Verifies every planned file and symbol against actual repository disk AST (flagging
   hallucinated files/symbols).
4. Checks implementation completeness after Step 4/5: if the verified plan requires edits across
   multiple real files and the candidate patch only touched a subset, produces grounded feedback
   with exact disk source for the missing file(s).
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from graphlox.product.graph_model import EdgeKind
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import (
    ExplorationBundle,
    RepositoryExplorer,
)
from graphlox.product.v31_context_investigation.context_organizer import classify_file_tier

_MULTIFILE_PLAN_SYSTEM = (
    "You are a senior Python architect designing a complete, minimal bug fix that may span MULTIPLE files. "
    "Inspect the issue analysis, cross-file dependency map, and retrieved source code carefully. "
    "Check whether a base class, subclass, parallel module, or wrapper class shares the same bug or API!\n"
    "Return ONLY valid JSON with these exact keys:\n"
    '{"root_cause": str, "affected_files": [str], '
    '"dependency_map": [{"source": str, "target": str, "relation": str}], '
    '"per_file_changes": [{"file": str, "symbol": str, "change": str}], '
    '"targeted_tests": [str], "risks": [str]}\n'
    "Rules: Name ONLY real repository files and symbols. Include ALL files required for a complete fix."
)


@dataclass(frozen=True, slots=True)
class MultiFilePlan:
    root_cause: str
    files_to_modify: tuple[str, ...]
    symbols_to_modify: tuple[str, ...]
    proposed_changes: tuple[str, ...]
    per_file_changes: tuple[dict[str, str], ...]
    dependency_map: tuple[dict[str, str], ...]
    targeted_tests: tuple[str, ...]
    risks: tuple[str, ...]
    verified_existing_files: tuple[str, ...]
    verified_symbols: tuple[str, ...]
    nonexistent_files_flagged: tuple[str, ...]
    nonexistent_symbols_flagged: tuple[str, ...]
    source_dependency_hints: tuple[dict[str, str], ...]
    expanded_symbol_blocks_count: int
    parse_ok: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "root_cause": self.root_cause,
            "files_to_modify": list(self.files_to_modify),
            "symbols_to_modify": list(self.symbols_to_modify),
            "proposed_changes": list(self.proposed_changes),
            "per_file_changes": [dict(x) for x in self.per_file_changes],
            "dependency_map": [dict(x) for x in self.dependency_map],
            "targeted_tests": list(self.targeted_tests),
            "risks": list(self.risks),
            "verified_existing_files": list(self.verified_existing_files),
            "verified_symbols": list(self.verified_symbols),
            "nonexistent_files_flagged": list(self.nonexistent_files_flagged),
            "nonexistent_symbols_flagged": list(self.nonexistent_symbols_flagged),
            "source_dependency_hints": [dict(x) for x in self.source_dependency_hints],
            "expanded_symbol_blocks_count": self.expanded_symbol_blocks_count,
            "parse_ok": self.parse_ok,
        }


def _parse_json_obj(raw: str) -> dict[str, Any] | None:
    clean = raw.strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", clean, re.DOTALL)
    if m:
        clean = m.group(1).strip()
    s, e = clean.find("{"), clean.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        obj = json.loads(clean[s : e + 1])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _file_has_symbol(explorer: RepositoryExplorer, rel_path: str, symbol_name: str) -> bool:
    p = explorer._safe_file(rel_path)
    if p is None or not symbol_name.strip():
        return False
    text = p.read_text(encoding="utf-8", errors="replace")
    short = symbol_name.split(".")[-1].strip().lower()
    if not short:
        return False
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return short in text.lower()
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.lower() == short:
                return True
    return False


class MultiFilePlanner:
    """Source-grounded cross-file dependency mapper, planner, and completeness verifier."""

    def extract_source_dependency_map(
        self,
        explorer: RepositoryExplorer,
        selected_files: list[str],
        mentioned_symbols: tuple[str, ...],
    ) -> tuple[list[dict[str, str]], list[str]]:
        """Extract verified cross-file edges (IMPORTS/CALLS/INHERITS/TESTS) & related test files."""
        dep_hints: list[dict[str, str]] = []
        seen_edges: set[tuple[str, str, str]] = set()
        related_tests: list[str] = []

        impl_files = [f for f in selected_files if classify_file_tier(f) == 3][:5]

        # 1. GraphLox lazy SQLite graph edges
        if explorer.engine.store.is_sqlite_ready():
            try:
                for fp in impl_files:
                    nodes = explorer.engine.store.query_nodes_by_file_lazy(fp)
                    fnode = next((n for n in nodes if n.kind.value == "file"), None)
                    if fnode is None:
                        continue
                    for edge in explorer.engine.store.query_edges_for_node_lazy(fnode.node_id):
                        if edge.kind not in (EdgeKind.IMPORTS, EdgeKind.CALLS, EdgeKind.INHERITS, EdgeKind.TESTS):
                            continue
                        other_id = edge.target_id if edge.source_id == fnode.node_id else edge.source_id
                        onode = explorer.engine.store.get_node_lazy(other_id)
                        if not onode or not onode.file_path or onode.file_path == fp:
                            continue
                        if edge.kind == EdgeKind.TESTS:
                            if onode.file_path not in related_tests:
                                related_tests.append(onode.file_path)
                            continue
                        if classify_file_tier(onode.file_path) != 3:
                            continue
                        src_f = fp if edge.source_id == fnode.node_id else onode.file_path
                        dst_f = onode.file_path if edge.source_id == fnode.node_id else fp
                        key = (src_f, edge.kind.value, dst_f)
                        if key not in seen_edges and len(dep_hints) < 12:
                            seen_edges.add(key)
                            dep_hints.append({"source": src_f, "relation": edge.kind.value, "target": dst_f})
            except Exception:
                pass

        # 2. Sibling-symbol & direct AST import checks across retrieved impl files!
        short_syms = [s.split(".")[-1].strip() for s in mentioned_symbols[:8] if s.strip()]
        for sym in short_syms:
            holders = [fp for fp in impl_files if _file_has_symbol(explorer, fp, sym)]
            if len(holders) >= 2:
                for i in range(len(holders) - 1):
                    key = (holders[i], f"shared_symbol:{sym}", holders[i + 1])
                    if key not in seen_edges and len(dep_hints) < 15:
                        seen_edges.add(key)
                        dep_hints.append({"source": holders[i], "relation": f"shared_symbol:{sym}", "target": holders[i + 1]})

        # 3. Direct AST cross-file import & shared non-trivial method detection among impl_files
        file_defs: dict[str, set[str]] = {}
        file_imports: dict[str, set[str]] = {}
        for fp in impl_files:
            p = explorer._safe_file(fp)
            if p is None or p.suffix != ".py":
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            defs: set[str] = set()
            imps: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if len(node.name) >= 5 and not node.name.startswith("__"):
                        defs.add(node.name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imps.add(node.module.split(".")[-1])
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        imps.add(a.name.split(".")[-1])
            file_defs[fp] = defs
            file_imports[fp] = imps

        for i, fp_a in enumerate(impl_files):
            stem_a = fp_a.rsplit("/", 1)[-1].removesuffix(".py")
            for fp_b in impl_files[i + 1 :]:
                stem_b = fp_b.rsplit("/", 1)[-1].removesuffix(".py")
                if stem_b in file_imports.get(fp_a, set()):
                    key = (fp_a, "ast_imports", fp_b)
                    if key not in seen_edges and len(dep_hints) < 15:
                        seen_edges.add(key)
                        dep_hints.append({"source": fp_a, "relation": "ast_imports", "target": fp_b})
                if stem_a in file_imports.get(fp_b, set()):
                    key = (fp_b, "ast_imports", fp_a)
                    if key not in seen_edges and len(dep_hints) < 15:
                        seen_edges.add(key)
                        dep_hints.append({"source": fp_b, "relation": "ast_imports", "target": fp_a})
                shared = sorted(file_defs.get(fp_a, set()) & file_defs.get(fp_b, set()))
                if shared:
                    key = (fp_a, f"parallel_methods:{','.join(shared[:3])}", fp_b)
                    if key not in seen_edges and len(dep_hints) < 15:
                        seen_edges.add(key)
                        dep_hints.append({"source": fp_a, "relation": f"parallel_methods:{','.join(shared[:3])}", "target": fp_b})

        return dep_hints, related_tests[:5]

    def plan(
        self,
        *,
        issue_description: str,
        analysis: IssueAnalysis,
        bundle: ExplorationBundle,
        explorer: RepositoryExplorer,
        llm_call: Callable[[str, str, int], dict[str, Any]] | None = None,
    ) -> tuple[MultiFilePlan, dict[str, Any]]:
        """Produce and source-verify a cross-file `MultiFilePlan`."""
        dep_hints, rel_tests = self.extract_source_dependency_map(
            explorer, bundle.selected_files, analysis.mentioned_symbols
        )
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "wall_s": 0.0}

        if llm_call is None:
            impl_files = tuple(f for f in bundle.selected_files if classify_file_tier(f) == 3 and explorer._safe_file(f))[:3]
            plan_obj = MultiFilePlan(
                root_cause=analysis.bug_summary,
                files_to_modify=impl_files,
                symbols_to_modify=analysis.mentioned_symbols[:4],
                proposed_changes=("Apply synchronized fix across affected files.",),
                per_file_changes=tuple({"file": f, "symbol": "", "change": "Fix bug"} for f in impl_files),
                dependency_map=tuple(dep_hints[:6]),
                targeted_tests=tuple(rel_tests[:3]),
                risks=("Preserve existing tests and API compatibility.",),
                verified_existing_files=impl_files,
                verified_symbols=(),
                nonexistent_files_flagged=(),
                nonexistent_symbols_flagged=(),
                source_dependency_hints=tuple(dep_hints),
                expanded_symbol_blocks_count=0,
                parse_ok=True,
            )
            return plan_obj, usage

        dep_lines = "\n".join(
            f"- {d['source']} --[{d['relation']}]--> {d['target']}" for d in dep_hints[:10]
        ) or "- (no direct graph edges among top files)"
        impl_candidates = [f for f in bundle.selected_files if classify_file_tier(f) == 3]
        test_candidates = list(dict.fromkeys([*rel_tests, *bundle.related_test_files, *[f for f in bundle.selected_files if classify_file_tier(f) == 4]]))[:5]

        user_prompt = (
            f"## Issue Analysis\n"
            f"- Bug: {analysis.bug_summary}\n"
            f"- Current: {analysis.current_behavior}\n"
            f"- Expected: {analysis.expected_behavior}\n"
            f"- Constraints: {', '.join(analysis.constraints)}\n\n"
            f"## Candidate Implementation Files (Check ALL for Parallel/Base/Wrapper Impact)\n"
            + "\n".join(f"- {f}" for f in impl_candidates[:6])
            + f"\n\n## Verified Cross-File Dependency Map\n{dep_lines}\n\n"
            + f"## Candidate Related Tests\n"
            + ("\n".join(f"- {t}" for t in test_candidates) or "- (none discovered)")
            + f"\n\n## Retrieved Source Context\n{bundle.rendered_context}\n\n"
            "Return ONLY the JSON cross-file implementation plan."
        )
        res = llm_call(_MULTIFILE_PLAN_SYSTEM, user_prompt, 440)
        usage = {
            "prompt_tokens": res.get("prompt_tokens", 0),
            "completion_tokens": res.get("completion_tokens", 0),
            "wall_s": res.get("wall_s", 0.0),
        }
        parsed = _parse_json_obj(res.get("raw_response", "")) if res.get("ok") else None

        if parsed:
            raw_files = [str(x).strip().strip("`\"'") for x in (parsed.get("affected_files") or parsed.get("files_to_modify") or []) if str(x).strip()]
            raw_pfc = parsed.get("per_file_changes") or []
            pfc: list[dict[str, str]] = []
            syms: list[str] = []
            changes: list[str] = []
            for item in raw_pfc:
                if isinstance(item, dict):
                    fp = str(item.get("file") or "").strip().strip("`\"'")
                    sy = str(item.get("symbol") or "").strip().strip("`\"'")
                    ch = str(item.get("change") or "").strip()
                    if fp and fp not in raw_files:
                        raw_files.append(fp)
                    if sy and sy not in syms:
                        syms.append(sy)
                    if ch:
                        changes.append(f"{fp} ({sy}): {ch}" if fp else ch)
                    pfc.append({"file": fp, "symbol": sy, "change": ch})
            if not syms:
                syms = [str(x).strip() for x in (parsed.get("symbols_to_modify") or analysis.mentioned_symbols[:4]) if str(x).strip()]
            if not changes:
                changes = [str(x).strip() for x in (parsed.get("proposed_changes") or ["Apply targeted fix."]) if str(x).strip()]
            dep_map = [
                {
                    "source": str(d.get("source") or ""),
                    "target": str(d.get("target") or ""),
                    "relation": str(d.get("relation") or ""),
                }
                for d in (parsed.get("dependency_map") or [])
                if isinstance(d, dict)
            ]
            t_tests = [str(x).strip() for x in (parsed.get("targeted_tests") or test_candidates[:3]) if str(x).strip()]
            risks = [str(x).strip() for x in (parsed.get("risks") or []) if str(x).strip()]
            root_cause = str(parsed.get("root_cause") or analysis.bug_summary)
            parse_ok = True
        else:
            raw_files = impl_candidates[:2]
            syms = list(analysis.mentioned_symbols[:4])
            changes = ["Apply minimal targeted fix."]
            pfc = [{"file": f, "symbol": "", "change": "Apply minimal fix."} for f in raw_files]
            dep_map = dep_hints[:5]
            t_tests = test_candidates[:3]
            risks = ["Avoid regressions."]
            root_cause = analysis.bug_summary
            parse_ok = False

        # Verify every planned file and symbol against actual disk source!
        verified_files: list[str] = []
        nonexistent_files: list[str] = []
        for fp in raw_files:
            if explorer._safe_file(fp) is not None:
                if fp not in verified_files:
                    verified_files.append(fp)
            else:
                nonexistent_files.append(fp)

        verified_syms: list[str] = []
        nonexistent_syms: list[str] = []
        check_files = verified_files or impl_candidates[:2]
        for sy in syms[:8]:
            if any(_file_has_symbol(explorer, fp, sy) for fp in check_files):
                if sy not in verified_syms:
                    verified_syms.append(sy)
            else:
                nonexistent_syms.append(sy)

        plan_obj = MultiFilePlan(
            root_cause=root_cause,
            files_to_modify=tuple(raw_files[:5]),
            symbols_to_modify=tuple(syms[:8]),
            proposed_changes=tuple(changes[:6]),
            per_file_changes=tuple(pfc[:6]),
            dependency_map=tuple(dep_map[:8]),
            targeted_tests=tuple(t_tests[:5]),
            risks=tuple(risks[:4]),
            verified_existing_files=tuple(verified_files[:5]),
            verified_symbols=tuple(verified_syms[:8]),
            nonexistent_files_flagged=tuple(nonexistent_files[:5]),
            nonexistent_symbols_flagged=tuple(nonexistent_syms[:8]),
            source_dependency_hints=tuple(dep_hints),
            expanded_symbol_blocks_count=0,
            parse_ok=parse_ok,
        )
        return plan_obj, usage

    def check_multifile_completeness(
        self,
        *,
        plan: MultiFilePlan,
        patched_files: list[str],
        delivered_files: set[str],
    ) -> list[str]:
        """Return list of verified planned implementation files missing from the current patch."""
        required = [
            f
            for f in plan.verified_existing_files
            if classify_file_tier(f) == 3 and f in delivered_files
        ]
        if len(required) < 2:
            return []
        patched_set = set(patched_files)
        return [f for f in required if f not in patched_set]
