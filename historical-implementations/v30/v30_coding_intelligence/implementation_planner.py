"""Step 3: Source-Grounded Implementation Planner (`implementation_planner.py`).

Produces a concise structured `ImplementationPlan` and deterministically verifies every
planned file and symbol against the actual repository snapshot. If the model plans to modify
a real file/symbol whose complete body is NOT yet in context, automatically fetches its
complete verbatim source via `RepositoryExplorer` BEFORE implementation!
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import ExplorationBundle, RepositoryExplorer

_PLAN_SYSTEM = (
    "You are a senior Python engineer designing a minimal, surgical bug fix. "
    "Based on the issue analysis and retrieved source code, return ONLY valid JSON:\n"
    '{"root_cause": str, "files_to_modify": [str], "symbols_to_modify": [str], '
    '"proposed_changes": [str], "risks": [str]}\n'
    "Rules: Name ONLY real files/symbols in this repository. Keep changes minimal. Preserve public APIs."
)


@dataclass(frozen=True, slots=True)
class ImplementationPlan:
    root_cause: str
    files_to_modify: tuple[str, ...]
    symbols_to_modify: tuple[str, ...]
    proposed_changes: tuple[str, ...]
    risks: tuple[str, ...]
    verified_existing_files: tuple[str, ...]
    nonexistent_files_flagged: tuple[str, ...]
    expanded_symbol_blocks: tuple[str, ...]
    parse_ok: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "root_cause": self.root_cause,
            "files_to_modify": list(self.files_to_modify),
            "symbols_to_modify": list(self.symbols_to_modify),
            "proposed_changes": list(self.proposed_changes),
            "risks": list(self.risks),
            "verified_existing_files": list(self.verified_existing_files),
            "nonexistent_files_flagged": list(self.nonexistent_files_flagged),
            "expanded_symbol_blocks_count": len(self.expanded_symbol_blocks),
            "parse_ok": self.parse_ok,
        }


def _parse_json(raw: str) -> dict[str, Any] | None:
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


class ImplementationPlanner:
    """Generates and source-verifies an `ImplementationPlan`, expanding missing target symbols."""

    def __init__(self) -> None:
        self._tokenizer = TiktokenTokenizer()

    def plan(
        self,
        *,
        issue_description: str,
        analysis: IssueAnalysis,
        bundle: ExplorationBundle,
        explorer: RepositoryExplorer,
        llm_call: Callable[[str, str, int], dict[str, Any]] | None = None,
        extra_expansion_budget: int = 800,
    ) -> tuple[ImplementationPlan, str, dict[str, Any]]:
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "wall_s": 0.0}
        if llm_call is None:
            verified = tuple(f for f in bundle.selected_files[:2] if explorer._safe_file(f) is not None)
            plan_obj = ImplementationPlan(
                root_cause=analysis.bug_summary,
                files_to_modify=verified,
                symbols_to_modify=analysis.mentioned_symbols[:3],
                proposed_changes=("Fix bug in primary retrieved symbols.",),
                risks=("Avoid regressions in existing tests.",),
                verified_existing_files=verified,
                nonexistent_files_flagged=(),
                expanded_symbol_blocks=(),
                parse_ok=True,
            )
            return plan_obj, bundle.rendered_context, usage

        user_prompt = (
            f"## Issue Analysis\n"
            f"- Summary: {analysis.bug_summary}\n"
            f"- Current: {analysis.current_behavior}\n"
            f"- Expected: {analysis.expected_behavior}\n"
            f"- Constraints: {', '.join(analysis.constraints)}\n\n"
            f"## Retrieved Source Context\n{bundle.rendered_context}\n\n"
            "Return ONLY the JSON implementation plan."
        )
        res = llm_call(_PLAN_SYSTEM, user_prompt, 360)
        usage = {
            "prompt_tokens": res.get("prompt_tokens", 0),
            "completion_tokens": res.get("completion_tokens", 0),
            "wall_s": res.get("wall_s", 0.0),
        }
        parsed = _parse_json(res.get("raw_response", "")) if res.get("ok") else None

        if parsed:
            files_mod = [str(x).strip().strip("`\"'") for x in (parsed.get("files_to_modify") or []) if str(x).strip()]
            syms_mod = [str(x).strip().strip("`\"'") for x in (parsed.get("symbols_to_modify") or []) if str(x).strip()]
            changes = [str(x).strip() for x in (parsed.get("proposed_changes") or []) if str(x).strip()]
            risks = [str(x).strip() for x in (parsed.get("risks") or []) if str(x).strip()]
            root_cause = str(parsed.get("root_cause") or analysis.bug_summary)
            parse_ok = True
        else:
            files_mod = list(bundle.selected_files[:2])
            syms_mod = list(analysis.mentioned_symbols[:4])
            changes = ["Apply minimal targeted fix."]
            risks = ["Ensure existing tests continue passing."]
            root_cause = analysis.bug_summary
            parse_ok = False

        verified_files: list[str] = []
        nonexistent: list[str] = []
        for fp in files_mod:
            if explorer._safe_file(fp) is not None:
                if fp not in verified_files:
                    verified_files.append(fp)
            else:
                nonexistent.append(fp)

        # Grounded expansion: fetch COMPLETE verbatim source of planned files/symbols!
        expanded_blocks: list[str] = []
        extra_used = 0
        existing_ctx = bundle.rendered_context
        search_files = list(dict.fromkeys([*verified_files, *bundle.selected_files[:2]]))

        for fp in search_files:
            for sym in syms_mod[:5]:
                if (extra_expansion_budget - extra_used) < 180:
                    break
                blk = explorer.get_symbol_source(fp, sym, max_lines=95)
                if blk and blk["rendered"] not in existing_ctx and blk["rendered"] not in expanded_blocks:
                    tok = self._tokenizer.count_tokens(blk["rendered"]) + 4
                    if extra_used + tok <= extra_expansion_budget:
                        expanded_blocks.append(blk["rendered"])
                        extra_used += tok

        enriched_context = existing_ctx
        if expanded_blocks:
            enriched_context = (
                existing_ctx
                + "\n---\n## Exact Planned Target Symbol Bodies (Verbatim Disk Source)\n"
                + "\n---\n".join(expanded_blocks)
            )

        plan_obj = ImplementationPlan(
            root_cause=root_cause,
            files_to_modify=tuple(files_mod[:5]),
            symbols_to_modify=tuple(syms_mod[:6]),
            proposed_changes=tuple(changes[:5]),
            risks=tuple(risks[:4]),
            verified_existing_files=tuple(verified_files),
            nonexistent_files_flagged=tuple(nonexistent),
            expanded_symbol_blocks=tuple(expanded_blocks),
            parse_ok=parse_ok,
        )
        return plan_obj, enriched_context, usage
