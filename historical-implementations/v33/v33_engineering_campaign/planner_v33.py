"""Structured, Dependency-Aware Multi-File Planner (`planner_v33.py`).

Resolves confirmed planner defects without modifying frozen `v3.1` prompts or using gold files:
  1. Deterministic truncated-JSON repair (`recover_truncated_plan_json`) when verbose/thinking
     outputs hit token limits mid-JSON (`plan_parse_ok=False` on 4/10 Claude runs), while refusing
     to invent missing required keys (`root_cause`, `affected_files`).
  2. Explicit `PlanStatus` (`VERIFIED_COMPLETE`, `REPAIRED_VERIFIED`, `INCOMPLETE_FLAGGED`,
     `EXPLICIT_PARSE_FAILURE`) instead of silently masquerading a weak 2-file heuristic fallback!
  3. Distinguishes `implementation_targets`, `companion_files`, and `targeted_tests` against real
     disk AST and `InferredRelationshipProvenance`.
  4. Preserves Step 2 ranking & relevance ordering (never alphabetical!) and detects incomplete
     plans before patch generation.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from graphlox.product.v30_coding_intelligence.issue_analyzer import IssueAnalysis
from graphlox.product.v30_coding_intelligence.repository_explorer import (
    ExplorationBundle,
    RepositoryExplorer,
)
from graphlox.product.v31_context_investigation.context_organizer import classify_file_tier
from graphlox.product.v31_context_investigation.multifile_planner import (
    MultiFilePlan,
    MultiFilePlanner,
    _MULTIFILE_PLAN_SYSTEM,
    _file_has_symbol,
    _parse_json_obj,
)
from graphlox.product.v32_bottleneck_corrections.patch_safety_policy import is_test_file_path
from graphlox.product.v33_engineering_campaign.reexport_resolver import InferredRelationshipProvenance


class PlanStatus(StrEnum):
    VERIFIED_COMPLETE = "verified_complete"
    REPAIRED_VERIFIED = "repaired_verified"
    INCOMPLETE_FLAGGED = "incomplete_flagged"
    EXPLICIT_PARSE_FAILURE = "explicit_parse_failure"


@dataclass(frozen=True, slots=True)
class MultiFilePlanV33:
    base_plan: MultiFilePlan
    plan_status: PlanStatus
    parse_mode: str  # "strict_json" | "repaired_truncated_json" | "deterministic_offline" | "failed_unparseable"
    implementation_targets: tuple[str, ...]
    companion_files: tuple[str, ...]
    dependency_explanations: tuple[str, ...]
    unnecessary_files_removed: tuple[str, ...]
    incompleteness_warnings: tuple[str, ...]
    planning_prompt_tokens: int
    planning_completion_tokens: int

    def to_dict(self) -> dict[str, Any]:
        d = self.base_plan.to_dict()
        d.update({
            "plan_status": self.plan_status.value,
            "parse_mode": self.parse_mode,
            "implementation_targets": list(self.implementation_targets),
            "companion_files": list(self.companion_files),
            "dependency_explanations": list(self.dependency_explanations),
            "unnecessary_files_removed": list(self.unnecessary_files_removed),
            "incompleteness_warnings": list(self.incompleteness_warnings),
            "planning_prompt_tokens": self.planning_prompt_tokens,
            "planning_completion_tokens": self.planning_completion_tokens,
        })
        return d


def recover_truncated_plan_json(raw: str) -> tuple[dict[str, Any] | None, str]:
    """Parse strict JSON first; if truncated mid-stream, deterministically close balanced containers
    ONLY when `root_cause` and `affected_files` are already intact."""
    strict = _parse_json_obj(raw)
    if strict is not None:
        return strict, "strict_json"

    clean = raw.strip()
    if clean.startswith("```"):
        lines = clean.splitlines()
        clean = "\n".join(ln for ln in lines[1:] if not ln.strip().startswith("```")).strip()
    s = clean.find("{")
    if s == -1:
        return None, "failed_unparseable"
    frag = clean[s:]

    # Trim back to last safe separator (`,`, `]`, `}`, `"`) outside an unclosed string
    for cut in range(len(frag), max(10, len(frag) - 420), -1):
        prefix = frag[:cut].rstrip().rstrip(",")
        stack: list[str] = []
        in_str = False
        esc = False
        valid_scan = True
        for ch in prefix:
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch in "{[":
                    stack.append("}" if ch == "{" else "]")
                elif ch in "}]":
                    if not stack or stack[-1] != ch:
                        valid_scan = False
                        break
                    stack.pop()
        if not valid_scan or in_str or not stack:
            continue
        candidate = prefix + "".join(reversed(stack))
        try:
            obj = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("root_cause") and (obj.get("affected_files") or obj.get("files_to_modify")):
            return obj, "repaired_truncated_json"

    return None, "failed_unparseable"


class StructuredMultiFilePlannerV33:
    """AST- and provenance-verified v3.3 planner with explicit failure & companion tracking."""

    def __init__(self) -> None:
        self._v31_planner = MultiFilePlanner()

    def plan(
        self,
        *,
        issue_description: str,
        analysis: IssueAnalysis,
        bundle: ExplorationBundle,
        explorer: RepositoryExplorer,
        provenances: tuple[InferredRelationshipProvenance, ...] = (),
        llm_call: Callable[[str, str, int], dict[str, Any]] | None = None,
        plan_max_tokens: int = 900,
    ) -> tuple[MultiFilePlanV33, dict[str, Any]]:
        dep_hints, rel_tests = self._v31_planner.extract_source_dependency_map(
            explorer, bundle.selected_files, analysis.mentioned_symbols
        )
        # Enrich `dep_hints` with AST-proven relationships (`InferredRelationshipProvenance`)
        seen_dep = {(d["source"], d["relation"], d["target"]) for d in dep_hints}
        dep_explanations: list[str] = []
        proven_companion_map: dict[str, list[InferredRelationshipProvenance]] = {}

        for pv in provenances:
            if pv.source_file != pv.target_file:
                rel_lbl = f"{pv.relationship_kind.value}:{pv.target_symbol}"
                key = (pv.source_file, rel_lbl, pv.target_file)
                if key not in seen_dep:
                    seen_dep.add(key)
                    dep_hints.append({"source": pv.source_file, "relation": rel_lbl, "target": pv.target_file})
                via = f" via {pv.via_init_file}:{pv.via_init_line}" if pv.via_init_file else ""
                dep_explanations.append(
                    f"{pv.source_file}:{pv.source_line} ({pv.source_symbol}) -> "
                    f"{pv.target_file}:{pv.target_line} ({pv.target_symbol}) [{pv.relationship_kind.value}{via}]"
                )
                proven_companion_map.setdefault(pv.source_file, []).append(pv)
                proven_companion_map.setdefault(pv.target_file, []).append(pv)

        for d in dep_hints:
            msg = f"{d['source']} --[{d['relation']}]--> {d['target']}"
            if msg not in dep_explanations:
                dep_explanations.append(msg)

        # Preserve Step 2 relevance order for production candidates (never alphabetical!)
        ranked_impl = [
            f for f in bundle.selected_files
            if classify_file_tier(f) == 3 and not is_test_file_path(f) and explorer._safe_file(f) is not None
        ]
        rank_pos = {fp: idx for idx, fp in enumerate(ranked_impl)}
        test_candidates = list(dict.fromkeys([
            *rel_tests,
            *bundle.related_test_files,
            *[f for f in bundle.selected_files if is_test_file_path(f) or classify_file_tier(f) == 4],
        ]))[:5]

        usage = {"prompt_tokens": 0, "completion_tokens": 0, "wall_s": 0.0}

        if llm_call is None:
            # Deterministic offline structural plan grounded strictly in retrieved score order + AST provenance
            primary_targets = ranked_impl[:2]
            comp_files: list[str] = []
            for pf in list(primary_targets):
                for pv in proven_companion_map.get(pf, []):
                    other = pv.target_file if pv.source_file == pf else pv.source_file
                    if other in ranked_impl and other not in primary_targets and other not in comp_files:
                        comp_files.append(other)
            all_targets = [*primary_targets, *comp_files][:4]
            syms: list[str] = list(analysis.mentioned_symbols[:4])
            for pv in provenances:
                if pv.target_file in all_targets and pv.target_symbol not in syms:
                    syms.append(pv.target_symbol)
            verified_syms = [
                sy for sy in syms[:8]
                if any(_file_has_symbol(explorer, fp, sy) for fp in all_targets)
            ]
            base = MultiFilePlan(
                root_cause=analysis.bug_summary,
                files_to_modify=tuple(all_targets),
                symbols_to_modify=tuple(syms[:8]),
                proposed_changes=tuple(f"Modify {fp} consistently with cross-file dependencies." for fp in all_targets),
                per_file_changes=tuple({"file": fp, "symbol": "", "change": "Apply verified fix"} for fp in all_targets),
                dependency_map=tuple(dep_hints[:8]),
                targeted_tests=tuple(test_candidates[:3]),
                risks=("Preserve existing public APIs and pass-to-pass behavior.",),
                verified_existing_files=tuple(all_targets),
                verified_symbols=tuple(verified_syms),
                nonexistent_files_flagged=(),
                nonexistent_symbols_flagged=tuple(s for s in syms[:8] if s not in verified_syms),
                source_dependency_hints=tuple(dep_hints),
                expanded_symbol_blocks_count=0,
                parse_ok=bool(all_targets),
            )
            status = PlanStatus.VERIFIED_COMPLETE if all_targets else PlanStatus.INCOMPLETE_FLAGGED
            warnings = () if all_targets else ("No verified production implementation targets discovered.",)
            return (
                MultiFilePlanV33(
                    base_plan=base,
                    plan_status=status,
                    parse_mode="deterministic_offline",
                    implementation_targets=tuple(primary_targets),
                    companion_files=tuple(comp_files),
                    dependency_explanations=tuple(dep_explanations[:10]),
                    unnecessary_files_removed=(),
                    incompleteness_warnings=warnings,
                    planning_prompt_tokens=0,
                    planning_completion_tokens=0,
                ),
                usage,
            )

        # Live / mocked LLM planning path (reuses frozen `_MULTIFILE_PLAN_SYSTEM` prompt verbatim!)
        dep_lines = "\n".join(f"- {e}" for e in dep_explanations[:10]) or "- (no direct graph edges among top files)"
        user_prompt = (
            f"## Issue Analysis\n"
            f"- Bug: {analysis.bug_summary}\n"
            f"- Current: {analysis.current_behavior}\n"
            f"- Expected: {analysis.expected_behavior}\n"
            f"- Constraints: {', '.join(analysis.constraints)}\n\n"
            f"## Candidate Implementation Files (Relevance-Ordered)\n"
            + "\n".join(f"- {f}" for f in ranked_impl[:6])
            + f"\n\n## Verified Cross-File Dependency Map\n{dep_lines}\n\n"
            + f"## Candidate Related Tests\n"
            + ("\n".join(f"- {t}" for t in test_candidates) or "- (none discovered)")
            + f"\n\n## Retrieved Source Context\n{bundle.rendered_context}\n\n"
            "Return ONLY the JSON cross-file implementation plan."
        )
        res = llm_call(_MULTIFILE_PLAN_SYSTEM, user_prompt, plan_max_tokens)
        usage = {
            "prompt_tokens": int(res.get("prompt_tokens", 0)),
            "completion_tokens": int(res.get("completion_tokens", 0)),
            "wall_s": float(res.get("wall_s", 0.0)),
        }
        parsed, parse_mode = recover_truncated_plan_json(res.get("raw_response", "")) if res.get("ok") else (None, "failed_unparseable")

        if parsed is None:
            # Fail EXPLICITLY (`EXPLICIT_PARSE_FAILURE`, `parse_ok=False`) — never silently enforce a bogus 2-file fallback!
            minimal_anchor = tuple(ranked_impl[:1])
            base_fail = MultiFilePlan(
                root_cause=analysis.bug_summary,
                files_to_modify=minimal_anchor,
                symbols_to_modify=analysis.mentioned_symbols[:4],
                proposed_changes=("Fallback single-anchor localization due to explicit plan parse failure.",),
                per_file_changes=tuple({"file": f, "symbol": "", "change": "Primary anchor"} for f in minimal_anchor),
                dependency_map=tuple(dep_hints[:6]),
                targeted_tests=tuple(test_candidates[:3]),
                risks=("Plan JSON failed to parse; multi-file completeness enforcement disabled.",),
                verified_existing_files=minimal_anchor,
                verified_symbols=(),
                nonexistent_files_flagged=(),
                nonexistent_symbols_flagged=(),
                source_dependency_hints=tuple(dep_hints),
                expanded_symbol_blocks_count=0,
                parse_ok=False,
            )
            return (
                MultiFilePlanV33(
                    base_plan=base_fail,
                    plan_status=PlanStatus.EXPLICIT_PARSE_FAILURE,
                    parse_mode=parse_mode,
                    implementation_targets=minimal_anchor,
                    companion_files=(),
                    dependency_explanations=tuple(dep_explanations[:10]),
                    unnecessary_files_removed=(),
                    incompleteness_warnings=("LLM plan response could not be parsed as valid or repairable JSON.",),
                    planning_prompt_tokens=usage["prompt_tokens"],
                    planning_completion_tokens=usage["completion_tokens"],
                ),
                usage,
            )

        # Extract, sanitize, separate tests/docs, and preserve relevance ordering
        raw_files = [
            str(x).strip().strip("`\"'")
            for x in (parsed.get("affected_files") or parsed.get("files_to_modify") or [])
            if str(x).strip()
        ]
        pfc: list[dict[str, str]] = []
        syms: list[str] = []
        changes: list[str] = []
        for item in (parsed.get("per_file_changes") or []):
            if isinstance(item, dict):
                fp = str(item.get("file") or "").strip().strip("`\"'")
                sy = str(item.get("symbol") or "").strip().strip("`\"'")
                ch = str(item.get("change") or "").strip()
                if fp and fp not in raw_files:
                    raw_files.append(fp)
                if sy and sy not in syms:
                    syms.append(sy)
                if ch and not is_test_file_path(fp):
                    changes.append(f"{fp} ({sy}): {ch}" if fp else ch)
                if not is_test_file_path(fp):
                    pfc.append({"file": fp, "symbol": sy, "change": ch})

        if not syms:
            syms = [str(x).strip() for x in (parsed.get("symbols_to_modify") or analysis.mentioned_symbols[:4]) if str(x).strip()]
        if not changes:
            changes = [str(x).strip() for x in (parsed.get("proposed_changes") or ["Apply targeted fix."]) if str(x).strip()]

        unnecessary_removed: list[str] = []
        nonexistent_files: list[str] = []
        verified_prod: list[str] = []
        t_tests = [str(x).strip() for x in (parsed.get("targeted_tests") or test_candidates[:3]) if str(x).strip()]

        for fp in raw_files:
            if is_test_file_path(fp):
                unnecessary_removed.append(fp)
                if fp not in t_tests:
                    t_tests.append(fp)
                continue
            if classify_file_tier(fp) >= 5:
                unnecessary_removed.append(fp)
                continue
            if explorer._safe_file(fp) is None:
                nonexistent_files.append(fp)
                continue
            if fp not in verified_prod:
                verified_prod.append(fp)

        # Preserve Step 2 relevance rank order among verified files (never alphabetical!)
        verified_prod.sort(key=lambda fp: (rank_pos.get(fp, 999), raw_files.index(fp) if fp in raw_files else 999))

        # Separate primary implementation targets vs AST-linked companion files
        comp_files_live: list[str] = []
        for fp in verified_prod[1:]:
            if fp in proven_companion_map:
                comp_files_live.append(fp)

        warnings_list: list[str] = []
        if not verified_prod:
            warnings_list.append("Plan named zero existing production implementation files.")
        for pf in verified_prod[:2]:
            for pv in proven_companion_map.get(pf, []):
                other = pv.target_file if pv.source_file == pf else pv.source_file
                if other in ranked_impl[:5] and other not in verified_prod and pv.confidence >= 0.90:
                    warnings_list.append(
                        f"High-confidence AST companion {other} ({pv.relationship_kind.value} -> {pv.target_symbol}) omitted from plan."
                    )

        verified_syms: list[str] = []
        nonexistent_syms: list[str] = []
        check_pool = verified_prod or ranked_impl[:2]
        for sy in syms[:8]:
            if any(_file_has_symbol(explorer, fp, sy) for fp in check_pool):
                if sy not in verified_syms:
                    verified_syms.append(sy)
            else:
                nonexistent_syms.append(sy)

        dep_map = [
            {"source": str(d.get("source") or ""), "target": str(d.get("target") or ""), "relation": str(d.get("relation") or "")}
            for d in (parsed.get("dependency_map") or dep_hints[:6])
            if isinstance(d, dict)
        ]
        risks = [str(x).strip() for x in (parsed.get("risks") or []) if str(x).strip()]
        root_cause = str(parsed.get("root_cause") or analysis.bug_summary)

        status = (
            PlanStatus.INCOMPLETE_FLAGGED
            if (not verified_prod or warnings_list)
            else (PlanStatus.REPAIRED_VERIFIED if parse_mode == "repaired_truncated_json" else PlanStatus.VERIFIED_COMPLETE)
        )

        base_plan = MultiFilePlan(
            root_cause=root_cause,
            files_to_modify=tuple(verified_prod[:5]),
            symbols_to_modify=tuple(syms[:8]),
            proposed_changes=tuple(changes[:6]),
            per_file_changes=tuple(pfc[:6]),
            dependency_map=tuple(dep_map[:8]),
            targeted_tests=tuple(t_tests[:5]),
            risks=tuple(risks[:4]),
            verified_existing_files=tuple(verified_prod[:5]),
            verified_symbols=tuple(verified_syms[:8]),
            nonexistent_files_flagged=tuple(nonexistent_files[:5]),
            nonexistent_symbols_flagged=tuple(nonexistent_syms[:8]),
            source_dependency_hints=tuple(dep_hints),
            expanded_symbol_blocks_count=0,
            parse_ok=bool(verified_prod),
        )
        return (
            MultiFilePlanV33(
                base_plan=base_plan,
                plan_status=status,
                parse_mode=parse_mode,
                implementation_targets=tuple(f for f in verified_prod[:5] if f not in comp_files_live),
                companion_files=tuple(comp_files_live),
                dependency_explanations=tuple(dep_explanations[:10]),
                unnecessary_files_removed=tuple(unnecessary_removed),
                incompleteness_warnings=tuple(warnings_list),
                planning_prompt_tokens=usage["prompt_tokens"],
                planning_completion_tokens=usage["completion_tokens"],
            ),
            usage,
        )
