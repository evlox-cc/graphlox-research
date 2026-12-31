"""Comprehensive unit and integration tests for ADCO v1.3 (RQ-A, RQ-B, RQ-C, V0–V7, Accounting)."""

from __future__ import annotations

from pathlib import Path

import pytest

from graphlox.adco_v121 import ADCOv121Assembler, ADCOv121Config
from graphlox.adco_v13 import (
    ADCOv13Config,
    ADCOv13Engine,
    AgentTrajectoryLedger,
    ComparisonProtocol,
    EdgeRenderingStrategy,
    FailureClass,
    OraclePilotSpec,
    StoppingStrategy,
    TestSelectionStrategy,
    TurnUsageRecord,
    is_test_symbol,
    make_ablation_presets,
    prompt_has_explicit_test_intent,
    render_dependency_edges_v13,
)
from graphlox.assembly.models import AssemblyConfig, AssemblyMode
from graphlox.graph.builder import build_code_graph
from graphlox.ingestion.pipeline import extract_python_repository
from graphlox.intelligence.expansion import TaskKind
from graphlox.models import CodeGraph, ContextTier
from graphlox.optimization.tokenizer import TiktokenTokenizer


def _build_repo_graph(tmp_path: Path) -> CodeGraph:
    repo = tmp_path / "mini_django_like"
    files = {
        "pkg/core.py": (
            "class QueryEngine:\n"
            "    def execute(self, expr: str) -> list:\n"
            "        parsed = parse_expr(expr)\n"
            "        return compile_sql(parsed)\n\n"
            "def parse_expr(expr: str) -> dict:\n"
            "    return {'raw': expr}\n\n"
            "def compile_sql(node: dict) -> list:\n"
            "    return [node['raw']]\n\n"
            "def unrelated_helper(x: int) -> int:\n"
            "    return x + 1\n"
        ),
        "tests/test_core.py": (
            "from pkg.core import QueryEngine, parse_expr\n\n"
            "def test_query_engine_execute():\n"
            "    eng = QueryEngine()\n"
            "    assert eng.execute('a=1') == ['a=1']\n\n"
            "def test_parse_expr_basic():\n"
            "    assert parse_expr('x') == {'raw': 'x'}\n"
        ),
    }
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    ext = extract_python_repository(repo, include_tier3_content=True)
    return build_code_graph(ext, enable_oop_resolution=True)


# =====================================================================
# RQ-A: Edge Rendering Tests
# =====================================================================


def test_edge_rendering_preserves_all_edges_in_compact_and_grouped(tmp_path: Path) -> None:
    g = _build_repo_graph(tmp_path)
    tok = TiktokenTokenizer()
    state = {s.symbol_id: ContextTier.TIER_2_SIGNATURE for s in g.symbols()}

    r_verb = render_dependency_edges_v13(
        graph=g, active_state=state, strategy=EdgeRenderingStrategy.VERBOSE_V121, tokenizer=tok
    )
    r_qname = render_dependency_edges_v13(
        graph=g, active_state=state, strategy=EdgeRenderingStrategy.COMPACT_QNAME, tokenizer=tok
    )
    r_grp = render_dependency_edges_v13(
        graph=g, active_state=state, strategy=EdgeRenderingStrategy.GROUPED_ADJACENCY, tokenizer=tok
    )
    r_topk = render_dependency_edges_v13(
        graph=g, active_state=state, strategy=EdgeRenderingStrategy.TOP_K_COMPACT, tokenizer=tok, top_k=2
    )

    assert r_verb.total_induced_edges > 0
    assert r_qname.represented_edges == r_verb.total_induced_edges
    assert r_qname.omitted_edges == 0
    assert r_grp.represented_edges == r_verb.total_induced_edges
    assert r_grp.omitted_edges == 0
    assert r_grp.represented_triples == r_verb.represented_triples
    assert r_grp.token_count < r_verb.token_count
    assert r_topk.represented_edges <= 2
    assert r_topk.represented_edges + r_topk.omitted_edges == r_verb.total_induced_edges


# =====================================================================
# RQ-B: Task-Aware Test Selection Tests
# =====================================================================


def test_test_selection_excludes_unrelated_tests_but_retains_for_test_tasks(tmp_path: Path) -> None:
    g = _build_repo_graph(tmp_path)
    assert prompt_has_explicit_test_intent("Write a unit test for QueryEngine", TaskKind.FEATURE)
    assert prompt_has_explicit_test_intent("Fix execute", TaskKind.TEST)
    assert not prompt_has_explicit_test_intent("Fix bug in QueryEngine.execute", TaskKind.BUG_FIX)

    cfg = ADCOv13Config(variant_id="V2", test_strategy=TestSelectionStrategy.TASK_INTENT_FILTER)
    eng = ADCOv13Engine(config=cfg)

    res_bug = eng.build_context(
        graph=g,
        task_text="Fix bug in QueryEngine.execute when parse_expr returns empty",
        token_budget=1500,
        task_kind=TaskKind.BUG_FIX,
    )
    assert res_bug.test_blocks_count == 0
    assert any("pkg/core.py" in f for f in res_bug.selected_files)

    res_test = eng.build_context(
        graph=g,
        task_text="Update test_query_engine_execute in tests/test_core.py",
        token_budget=1500,
        task_kind=TaskKind.TEST,
    )
    assert res_test.test_blocks_count > 0
    assert any(is_test_symbol(g, sid) for sid in res_test.selected_state)


# =====================================================================
# RQ-C: Early Stopping & V0–V7 Integration Tests
# =====================================================================


def test_v0_reproduces_v121_reference_byte_for_byte(tmp_path: Path) -> None:
    g = _build_repo_graph(tmp_path)
    prompt = "Trace how QueryEngine.execute calls parse_expr and compile_sql"
    v121 = ADCOv121Assembler(config=ADCOv121Config()).assemble_turn(
        graph=g,
        task_text=prompt,
        assembly_config=AssemblyConfig(mode=AssemblyMode.FRESH_RENDER, token_budget=1000),
        task_kind=TaskKind.EXPLAIN,
    )
    v0 = ADCOv13Engine(config=make_ablation_presets()["V0"]).build_context(
        graph=g, task_text=prompt, token_budget=1000, task_kind=TaskKind.EXPLAIN
    )
    assert v0.rendered_text == v121.rendered_text
    assert v0.total_tokens == v121.context.total_tokens


@pytest.mark.parametrize("variant_name", ["V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7"])
def test_all_ablation_variants_respect_budget_and_determinism(tmp_path: Path, variant_name: str) -> None:
    g = _build_repo_graph(tmp_path)
    cfg = make_ablation_presets()[variant_name]
    eng = ADCOv13Engine(config=cfg)
    prompt = "Fix bug in QueryEngine.execute calling parse_expr and compile_sql"

    r1 = eng.build_context(graph=g, task_text=prompt, token_budget=800, task_kind=TaskKind.BUG_FIX)
    r2 = eng.build_context(graph=g, task_text=prompt, token_budget=800, task_kind=TaskKind.BUG_FIX)
    assert r1.total_tokens <= 800
    assert r1.rendered_text == r2.rendered_text
    assert r1.stopping_reason == r2.stopping_reason
    assert len(r1.selected_state) >= 1


# =====================================================================
# RQ-D & RQ-E: Agent Accounting & Oracle Pilot Harness Tests
# =====================================================================


def test_agent_trajectory_ledger_and_oracle_pilot(tmp_path: Path) -> None:
    ledger = AgentTrajectoryLedger(
        run_id="run_001",
        task_id="task_001",
        system_arm="adco_v13_V7",
        protocol=ComparisonProtocol.NATURAL_EXPLORATION,
        model_id="qwen2.5-coder:32b",
        input_price_per_1m_usd=0.20,
        output_price_per_1m_usd=0.60,
    )
    ledger.add_turn(
        TurnUsageRecord(
            turn_index=1,
            provider_input_tokens=1500,
            provider_output_tokens=400,
            provider_cached_input_tokens=0,
            estimated_input_tokens=1480,
            estimated_output_tokens=395,
            tokenizer_id="tiktoken:cl100k_base",
            tool_calls_count=2,
            graphlox_context_tokens_estimated=900,
            latency_seconds=4.5,
        )
    )
    ledger.add_turn(
        TurnUsageRecord(
            turn_index=2,
            provider_input_tokens=2100,
            provider_output_tokens=250,
            provider_cached_input_tokens=1200,
            estimated_input_tokens=2050,
            estimated_output_tokens=245,
            tokenizer_id="tiktoken:cl100k_base",
            tool_calls_count=1,
            latency_seconds=3.1,
        )
    )
    ledger.task_succeeded = True
    out_file = tmp_path / "ledger.json"
    ledger.save_json(out_file)
    assert out_file.exists()
    assert ledger.cumulative_input_tokens == 3600
    assert ledger.cumulative_cached_input_tokens == 1200
    assert ledger.cumulative_output_tokens == 650
    assert ledger.total_tool_calls == 3
    assert ledger.uses_provider_counts is True

    pilot = OraclePilotSpec(pilot_id="pilot_01", model_id="qwen2.5-coder:32b", pilot_task_count=2)
    failed_ledger = AgentTrajectoryLedger(
        run_id="run_002",
        task_id="task_002",
        system_arm="adco_v13_V7",
        protocol=ComparisonProtocol.NATURAL_EXPLORATION,
        model_id="qwen2.5-coder:32b",
        task_succeeded=False,
        failure_classes=[FailureClass.PATCH_APPLICATION_FAILURE],
    )
    failed_ledger.add_turn(
        TurnUsageRecord(1, 1800, 300, 0, 1780, 290, "tiktoken:cl100k_base", 1, latency_seconds=2.0)
    )
    report = pilot.evaluate_pilot_readiness([ledger, failed_ledger])
    assert report["pass_rate"] == 0.5
    assert report["harness_ready_for_main_experiment"] is True
    assert report["tokens_per_solved_task"] == 5400.0
