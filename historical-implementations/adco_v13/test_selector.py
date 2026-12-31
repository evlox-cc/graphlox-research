"""RQ-B: Task-aware test-file classification and relevance weighting for ADCO v1.3."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from graphlox.adco_v121.intelligence import ADCOv121IntelligenceResult
from graphlox.adco_v13.config import ADCOv13Config, TestSelectionStrategy
from graphlox.intelligence.expansion import TaskKind
from graphlox.models import CodeGraph, RelationshipType, ResolutionStatus, SymbolType

_TEST_INTENT_RE = re.compile(
    r"\b(unit\s+test|regression\s+test|pytest|runtests|testcase|test_\w+|tests/[a-zA-Z0-9_./-]+)\b",
    flags=re.IGNORECASE,
)


def is_test_symbol(graph: CodeGraph, symbol_id: str) -> bool:
    """Return True iff *symbol_id* is a test symbol or lives inside a test file."""
    sym = graph.get_symbol(symbol_id)
    if sym is None:
        return False
    if sym.symbol_type == SymbolType.TEST:
        return True
    sf = graph.get_source_file(sym.file_id)
    if sf is None:
        return False
    rel = sf.relative_path.lower().replace("\\", "/")
    parts = rel.split("/")
    fname = parts[-1]
    if "tests" in parts or "test" in parts:
        return True
    if fname.startswith("test_") or fname.endswith("_test.py"):
        return True
    return False


def prompt_has_explicit_test_intent(task_text: str, task_kind: TaskKind) -> bool:
    """Return True iff the task is explicitly test-focused or names test files/functions."""
    if task_kind == TaskKind.TEST:
        return True
    return bool(_TEST_INTENT_RE.search(task_text or ""))


@dataclass(frozen=True, slots=True)
class TestPolicyDecision:
    """Per-symbol utility multiplier and eligibility decision under RQ-B."""

    test_symbol_ids: frozenset[str]
    explicit_test_intent: bool
    utility_multipliers: Mapping[str, float]  # symbol_id -> multiplier in [0.0, 1.0]
    excluded_test_ids: frozenset[str]


def evaluate_test_selection_policy(
    *,
    graph: CodeGraph,
    intel: ADCOv121IntelligenceResult,
    task_text: str,
    task_kind: TaskKind,
    config: ADCOv13Config,
) -> TestPolicyDecision:
    """Compute deterministic per-symbol test-file weights for Strategies A, B, C, or D."""
    strategy = config.test_strategy
    test_ids = frozenset(
        sid for sid in intel.closed_universe_ids if is_test_symbol(graph, sid)
    )
    explicit_intent = prompt_has_explicit_test_intent(task_text, task_kind)

    # Strategy A: Unmodified v1.2.1 behaviour
    if strategy == TestSelectionStrategy.V121_DEFAULT or not test_ids:
        return TestPolicyDecision(
            test_symbol_ids=test_ids,
            explicit_test_intent=explicit_intent,
            utility_multipliers={},
            excluded_test_ids=frozenset(),
        )

    # Identify explicitly requested test symbols (matched against Tier A explicit requirements)
    explicit_req_ids = {
        r.req_id
        for r in intel.base_intelligence.requirement_set.requirements
        if r.is_explicit
    }
    feat_map = {f.symbol_id: f for f in intel.base_intelligence.features}

    def _is_explicitly_matched(sid: str) -> bool:
        feat = feat_map.get(sid)
        if feat is None:
            return False
        return any(rid in explicit_req_ids for rid, _ in feat.requirement_matches)

    multipliers: dict[str, float] = {}
    excluded: set[str] = set()

    if strategy == TestSelectionStrategy.TASK_INTENT_FILTER:
        # Strategy B: Keep tests when task_kind==TEST or prompt has test intent;
        # otherwise exclude non-explicit test symbols from candidate pool.
        if not explicit_intent:
            for sid in test_ids:
                if not _is_explicitly_matched(sid):
                    multipliers[sid] = 0.0
                    excluded.add(sid)

    elif strategy == TestSelectionStrategy.RELEVANCE_GATED:
        # Strategy C: Keep tests at 1.0 only if explicit intent, explicit match,
        # or direct lexical score >= test_relevance_threshold; otherwise down-weight.
        if not explicit_intent:
            for sid in test_ids:
                lex = intel.lexical_scores.get(sid, 0.0)
                if not _is_explicitly_matched(sid) and lex < config.test_relevance_threshold:
                    multipliers[sid] = config.test_downweight_factor

    elif strategy == TestSelectionStrategy.CONDITIONAL_UTILITY:
        # Strategy D: Keep tests that directly test a high-relevance implementation symbol
        # via a resolved TESTS edge (at 0.5x), otherwise down-weight strongly (0.15x).
        if not explicit_intent:
            impl_seeds = {
                sid for sid in intel.base_intelligence.seed_symbol_ids if sid not in test_ids
            }
            for sid in test_ids:
                if _is_explicitly_matched(sid):
                    continue
                directly_tests_seed = False
                for rel in graph.outgoing_relationships(sid):
                    if (
                        rel.resolution_status == ResolutionStatus.RESOLVED
                        and rel.relation_type == RelationshipType.TESTS
                        and rel.target_symbol_id in impl_seeds
                    ):
                        directly_tests_seed = True
                        break
                multipliers[sid] = 0.50 if directly_tests_seed else config.test_downweight_factor

    return TestPolicyDecision(
        test_symbol_ids=test_ids,
        explicit_test_intent=explicit_intent,
        utility_multipliers=multipliers,
        excluded_test_ids=frozenset(excluded),
    )
