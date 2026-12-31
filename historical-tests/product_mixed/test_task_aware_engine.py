"""Comprehensive unit & integration tests for GraphLox Product Task-Aware Engine (v2.0.0)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from graphlox.product import (
    PRODUCT_ENGINE_VERSION,
    DiagnosticCategory,
    TaskAwareRetrievalEngine,
    TaskIntent,
    TaskUnderstandingEngine,
    split_identifier,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _build_ecommerce_repo(tmp_path: Path) -> Path:
    """Create a realistic multi-package repository for deterministic end-to-end tests."""
    repo = tmp_path / "shop_app"
    (repo / "payments").mkdir(parents=True)
    (repo / "orders").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "unrelated").mkdir(parents=True)

    (repo / "payments" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "payments" / "payment_gateway.py").write_text(
        '"""Payment gateway client."""\n\n'
        "class PaymentGateway:\n"
        "    def charge(self, amount_cents: int, token: str) -> str:\n"
        '        return f"txn_{amount_cents}_{token}"\n\n'
        "    def reverse_transaction(self, transaction_id: str, amount_cents: int) -> bool:\n"
        "        return bool(transaction_id) and amount_cents > 0\n",
        encoding="utf-8",
    )
    (repo / "payments" / "payment_model.py").write_text(
        "from dataclasses import dataclass\n\n"
        "@dataclass\n"
        "class Transaction:\n"
        "    transaction_id: str\n"
        "    order_id: str\n"
        "    amount_cents: int\n"
        '    status: str = "settled"\n',
        encoding="utf-8",
    )
    (repo / "orders" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "orders" / "order_service.py").write_text(
        "from payments.payment_model import Transaction\n\n"
        "class OrderService:\n"
        "    def mark_order_paid(self, order_id: str, txn: Transaction) -> str:\n"
        '        return f"{order_id}:{txn.status}"\n\n'
        "    def update_order_status(self, order_id: str, status: str) -> dict[str, str]:\n"
        '        return {"order_id": order_id, "status": status}\n',
        encoding="utf-8",
    )
    (repo / "payments" / "payment_service.py").write_text(
        "from orders.order_service import OrderService\n"
        "from payments.payment_gateway import PaymentGateway\n"
        "from payments.payment_model import Transaction\n\n"
        "class PaymentService:\n"
        "    def __init__(self, gateway: PaymentGateway, orders: OrderService) -> None:\n"
        "        self.gateway = gateway\n"
        "        self.orders = orders\n\n"
        "    def process_payment(self, order_id: str, amount_cents: int, token: str) -> Transaction:\n"
        "        txn_id = self.gateway.charge(amount_cents, token)\n"
        "        txn = Transaction(transaction_id=txn_id, order_id=order_id, amount_cents=amount_cents)\n"
        "        self.orders.mark_order_paid(order_id, txn)\n"
        "        return txn\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_payments.py").write_text(
        "from orders.order_service import OrderService\n"
        "from payments.payment_gateway import PaymentGateway\n"
        "from payments.payment_service import PaymentService\n\n"
        "def test_process_payment():\n"
        "    svc = PaymentService(PaymentGateway(), OrderService())\n"
        '    txn = svc.process_payment("ord_1", 500, "tok_abc")\n'
        '    assert txn.status == "settled"\n',
        encoding="utf-8",
    )
    (repo / "unrelated" / "weather_widget.py").write_text(
        "def render_weather_forecast(city: str, celsius: float) -> str:\n"
        '    return f"{city}: {celsius}C"\n',
        encoding="utf-8",
    )
    return repo


# =====================================================================
# 1. Task Understanding Tests (6 Realistic Coding Requests)
# =====================================================================


@pytest.mark.parametrize(
    ("request_text", "expected_intent", "expected_concept"),
    [
        ("I need to implement a refund system.", TaskIntent.IMPLEMENT_FEATURE, "payment"),
        ("Add JWT authentication middleware for API users.", TaskIntent.IMPLEMENT_FEATURE, "token"),
        ("Implement cursor-based pagination for list endpoints.", TaskIntent.IMPLEMENT_FEATURE, "cursor"),
        ("Build email and webhook notifications for order alerts.", TaskIntent.IMPLEMENT_FEATURE, "email"),
        ("Integrate Stripe payment gateway checkout webhooks.", TaskIntent.INTEGRATION, "gateway"),
        ("Create a database migration for adding an index column.", TaskIntent.MIGRATION, "schema"),
    ],
)
def test_task_understanding_realistic_requests(
    request_text: str,
    expected_intent: TaskIntent,
    expected_concept: str,
) -> None:
    engine = TaskUnderstandingEngine()
    spec = engine.understand(request_text)
    assert spec.intent == expected_intent
    concept_names = {c.name for c in spec.technical_concepts}
    assert expected_concept in concept_names
    assert spec.confidence > 0.4
    assert spec.search_terms


def test_task_understanding_identifier_splitting_and_external_opt_in() -> None:
    assert split_identifier("PaymentService.processRefund_v2") == (
        "payment",
        "service",
        "process",
        "refund",
        "v2",
    )
    with pytest.raises(ValueError, match="allow_external_transmission=True"):
        TaskUnderstandingEngine(llm_interpreter=object(), allow_external_transmission=False)


# =====================================================================
# 2. Hybrid Retrieval, Dependency Expansion & Irrelevant Rejection
# =====================================================================


def test_refund_system_end_to_end_discovery_expansion_and_irrelevant_rejection(
    tmp_path: Path,
) -> None:
    repo = _build_ecommerce_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)
    res = engine.retrieve("I need to implement a refund system.", token_budget=4000)

    assert res.engine_version == PRODUCT_ENGINE_VERSION
    assert res.freshness.is_fresh is True

    selected_files = set(res.budget_result.selected_files)
    # Must discover actual payment/order files via concept expansion + dependency edges
    assert "payments/payment_service.py" in selected_files
    assert "payments/payment_gateway.py" in selected_files
    assert "orders/order_service.py" in selected_files
    # Must reject completely unrelated weather module
    assert "unrelated/weather_widget.py" not in selected_files
    # Must include related test file via confirmed or inferred link
    assert "tests/test_payments.py" in selected_files
    # Must report uncertainty about explicit 'refund' not yet existing in repo
    assert any("refund" in note.lower() for note in res.uncertainty_notes)


# =====================================================================
# 3. Source-Grounded Context: Exact Lines, Indentation, Imports, Freshness
# =====================================================================


def test_source_grounded_context_exact_lines_indentation_and_freshness(tmp_path: Path) -> None:
    repo = _build_ecommerce_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)
    res = engine.retrieve(
        "Fix process_payment in PaymentService",
        token_budget=4000,
        surrounding_lines=2,
        include_line_numbers=True,
    )

    verbatim = [
        b for b in res.budget_result.selected_blocks if b.representation_kind == "verbatim_source"
    ]
    assert verbatim
    # Every verbatim block must match actual disk lines 100% identically (including indentation!)
    for blk in verbatim:
        disk_lines = (repo / blk.relative_path).read_text(encoding="utf-8").splitlines()
        assert blk.context_start_line is not None and blk.context_end_line is not None
        expected = "\n".join(disk_lines[blk.context_start_line - 1 : blk.context_end_line])
        assert blk.source_text == expected
        assert blk.is_fresh is True
        assert blk.provenance == "disk_verified"

    # Modify a file on disk without reconciling -> engine MUST detect stale index and NEVER fabricate
    ps_path = repo / "payments" / "payment_service.py"
    ps_path.write_text(ps_path.read_text(encoding="utf-8") + "\n# modified\n", encoding="utf-8")

    fresh = engine.check_freshness()
    assert fresh.is_fresh is False
    assert "payments/payment_service.py" in fresh.modified_files

    stale_res = engine.retrieve("Fix process_payment in PaymentService", token_budget=4000)
    assert any(d.category == DiagnosticCategory.STALE_INDEX for d in stale_res.diagnostics)
    assert "payments/payment_service.py" not in stale_res.budget_result.selected_files

    # Manual reconciliation refreshes ONLY the changed file and restores fresh retrieval
    inc = engine.reconcile()
    assert inc.files_reparsed == 1
    assert engine.check_freshness().is_fresh is True
    refreshed = engine.retrieve("Fix process_payment in PaymentService", token_budget=4000)
    assert "payments/payment_service.py" in refreshed.budget_result.selected_files


# =====================================================================
# 4. Token Accounting, Budget Overflow & Omission Reporting
# =====================================================================


def test_token_budget_strict_enforcement_and_omission_reporting(tmp_path: Path) -> None:
    repo = _build_ecommerce_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)
    tight = engine.retrieve("I need to implement a refund system.", token_budget=350)

    assert tight.budget_result.tokens_used <= 350
    assert tight.budget_result.remaining_budget == 350 - tight.budget_result.tokens_used
    assert len(tight.budget_result.omitted_candidates) > 0
    assert any(o.reason == "budget_exceeded" for o in tight.budget_result.omitted_candidates)


# =====================================================================
# 5. Research Protection Regression (ADCO v1.1 & v1.2.1 Unchanged)
# =====================================================================


def test_frozen_research_isolation_and_checksums() -> None:
    # Frozen ADCO v1.1 / v1.2.1 / live_eval must NEVER import graphlox.product
    for area in (
        PROJECT_ROOT / "src/graphlox/adco_v121",
        PROJECT_ROOT / "src/graphlox/optimization",
        PROJECT_ROOT / "src/graphlox/intelligence",
        PROJECT_ROOT / "src/graphlox/live_eval",
    ):
        for py_file in area.rglob("*.py"):
            txt = py_file.read_text(encoding="utf-8")
            assert not re.search(r"\bgraphlox\.product\b", txt), f"Frozen module imports product: {py_file}"

    # Verify frozen research artifact checksums
    expected = {
        PROJECT_ROOT / "research/15_adco_v1_1_specification.md": "581e408bb3b6424b2cabb93f171c70777a56408cb4a96afcecdc8e4e2793fc41",
        PROJECT_ROOT / "research/28_adco_v1_2_1_specification.md": "22fe3805a742d13ae7e026384ee615e30a97771fd9a3aaa5b483189852119702",
        PROJECT_ROOT / "research/37_phase_4_preregistered_experiment_protocol.md": "28ed263352952cede3dcc4bca13b86b12a3b1bcc962ce120d1c4307d79b0fcc8",
        PROJECT_ROOT / "research/datasets/phase_4_dataset_manifest.json": "feefd9255cc33a9b61b764aeac557c56ad754f1bdf1d51241a7cabcbb5ff144a",
        PROJECT_ROOT / "src/graphlox/intelligence/ppr.py": "35eaeb467e1548b084b8cd16d57ebd77bb88e37664fbc35ab12d153df09aadc8",
        PROJECT_ROOT / "src/graphlox/optimization/engine.py": "d386f57511a3eeeb36b294838707d08a2ca05350873311058221854bd5f35f97",
        PROJECT_ROOT / "src/graphlox/optimization/objective.py": "88451d448ce6c275522efce3b16c88dd9ee2876e3d4bd0be070e792fb17a5c36",
        PROJECT_ROOT / "src/graphlox/adco_v121/models.py": "1854f8062897e43caf76cc5773022a25ef69c4659e736cb712aefc57a4ef43d2",
    }
    for path, sha in expected.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha, f"Protected checksum mismatch: {path}"
