"""Step 1: Structured Issue Understanding (`issue_analyzer.py`).

Combines deterministic code-entity extraction (files, dotted paths, class/method names,
error types) with a concise, bounded LLM call producing structured JSON `IssueAnalysis`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

_FILE_HINT_RE = re.compile(r"\b([A-Za-z0-9_/-]+\.py)\b")
_BACKTICK_RE = re.compile(r"`([^`\n]{2,90})`")
_IDENT_DOTTED_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)\b")
_CAMEL_OR_SNAKE_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]{2,}|[a-z][a-z0-9]*_[a-z0-9_]+)\b")

_ISSUE_SYSTEM = (
    "You are a senior Python software engineer analyzing a bug report. "
    "Return ONLY valid JSON with these exact keys:\n"
    '{"bug_summary": str, "current_behavior": str, "expected_behavior": str, '
    '"constraints": [str], "target_symbols": [str], "target_files": [str], "search_queries": [str]}\n'
    "Keep each string concise (1 sentence). Provide 2 focused search_queries naming key classes, methods, or error paths."
)


@dataclass(frozen=True, slots=True)
class IssueAnalysis:
    bug_summary: str
    current_behavior: str
    expected_behavior: str
    constraints: tuple[str, ...]
    mentioned_files: tuple[str, ...]
    mentioned_symbols: tuple[str, ...]
    search_queries: tuple[str, ...]
    used_llm: bool
    parse_ok: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "bug_summary": self.bug_summary,
            "current_behavior": self.current_behavior,
            "expected_behavior": self.expected_behavior,
            "constraints": list(self.constraints),
            "mentioned_files": list(self.mentioned_files),
            "mentioned_symbols": list(self.mentioned_symbols),
            "search_queries": list(self.search_queries),
            "used_llm": self.used_llm,
            "parse_ok": self.parse_ok,
        }


def _extract_deterministic_hints(issue_text: str) -> tuple[list[str], list[str]]:
    files: list[str] = []
    symbols: list[str] = []
    for m in _FILE_HINT_RE.findall(issue_text):
        if m not in files:
            files.append(m)
    for bt in _BACKTICK_RE.findall(issue_text):
        clean = bt.strip().strip("()")
        if clean.endswith(".py") and clean not in files:
            files.append(clean)
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", clean) and len(clean) >= 3 and clean not in symbols:
            symbols.append(clean)
    for d in _IDENT_DOTTED_RE.findall(issue_text):
        if not d.endswith(".py") and d not in symbols:
            symbols.append(d)
    for ident in _CAMEL_OR_SNAKE_RE.findall(issue_text):
        if ident not in symbols and len(symbols) < 20:
            symbols.append(ident)
    return files[:8], symbols[:15]


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    clean = raw.strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", clean, re.DOTALL)
    if m:
        clean = m.group(1).strip()
    s = clean.find("{")
    e = clean.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        obj = json.loads(clean[s : e + 1])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


class IssueAnalyzer:
    """Produces a deterministic + model-assisted structured IssueAnalysis."""

    def analyze(
        self,
        issue_description: str,
        *,
        llm_call: Callable[[str, str, int], dict[str, Any]] | None = None,
    ) -> tuple[IssueAnalysis, dict[str, Any]]:
        det_files, det_syms = _extract_deterministic_hints(issue_description)
        usage: dict[str, Any] = {"prompt_tokens": 0, "completion_tokens": 0, "wall_s": 0.0}

        if llm_call is None:
            first_line = issue_description.strip().splitlines()[0][:180] if issue_description.strip() else ""
            q2 = " ".join(det_syms[:6]) if det_syms else first_line
            return (
                IssueAnalysis(
                    bug_summary=first_line,
                    current_behavior="See issue description.",
                    expected_behavior="Fix bug per issue specification.",
                    constraints=("Preserve public APIs and existing tests.",),
                    mentioned_files=tuple(det_files),
                    mentioned_symbols=tuple(det_syms),
                    search_queries=tuple(dict.fromkeys([q2, first_line]))[:2],
                    used_llm=False,
                    parse_ok=True,
                ),
                usage,
            )

        user_prompt = f"## Issue Report\n{issue_description.strip()[:3000]}\n\nReturn ONLY the JSON object."
        res = llm_call(_ISSUE_SYSTEM, user_prompt, 320)
        usage = {
            "prompt_tokens": res.get("prompt_tokens", 0),
            "completion_tokens": res.get("completion_tokens", 0),
            "wall_s": res.get("wall_s", 0.0),
        }
        parsed = _extract_json_object(res.get("raw_response", "")) if res.get("ok") else None

        if parsed:
            llm_files = [str(x).strip() for x in (parsed.get("target_files") or []) if str(x).strip()]
            llm_syms = [str(x).strip() for x in (parsed.get("target_symbols") or []) if str(x).strip()]
            llm_qs = [str(x).strip() for x in (parsed.get("search_queries") or []) if str(x).strip()]
            all_files = list(dict.fromkeys([*det_files, *llm_files]))[:8]
            all_syms = list(dict.fromkeys([*det_syms, *llm_syms]))[:16]
            all_qs = list(dict.fromkeys([*llm_qs, " ".join(all_syms[:6])]))[:3]
            return (
                IssueAnalysis(
                    bug_summary=str(parsed.get("bug_summary") or issue_description.strip()[:180]),
                    current_behavior=str(parsed.get("current_behavior") or ""),
                    expected_behavior=str(parsed.get("expected_behavior") or ""),
                    constraints=tuple(str(c) for c in (parsed.get("constraints") or [])[:5]),
                    mentioned_files=tuple(all_files),
                    mentioned_symbols=tuple(all_syms),
                    search_queries=tuple(q for q in all_qs if q),
                    used_llm=True,
                    parse_ok=True,
                ),
                usage,
            )

        first_line = issue_description.strip().splitlines()[0][:180] if issue_description.strip() else ""
        return (
            IssueAnalysis(
                bug_summary=first_line,
                current_behavior="Fallback deterministic parse.",
                expected_behavior="Resolve reported issue cleanly.",
                constraints=("Preserve public APIs.",),
                mentioned_files=tuple(det_files),
                mentioned_symbols=tuple(det_syms),
                search_queries=tuple(q for q in (" ".join(det_syms[:6]), first_line) if q)[:2],
                used_llm=True,
                parse_ok=False,
            ),
            usage,
        )
