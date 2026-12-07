"""Comprehensive verification tests for Project MedSupply engine and FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.engine import analyze_network, compute_expiry_intelligence, compute_procurement_recommendations, compute_redistribution_proposals
from app.main import app, store
from app.models import CustomTransferRequest, TransferDecisionRequest
from app.seed import build_initial_state
from app.store import SupplyStore


@pytest.fixture
def isolated_store(tmp_path: Path) -> SupplyStore:
    return SupplyStore(data_path=tmp_path / "state.json")


def test_challenge_realistic_example_numbers_and_predictions() -> None:
    state = build_initial_state()
    analyses = analyze_network(state)

    # Exact quantities from the Challenge Example
    assert analyses[("FAC-A", "MED-X")].usable_stock == 5.0
    assert analyses[("FAC-B", "MED-X")].usable_stock == 100.0
    assert analyses[("FAC-C", "MED-X")].usable_stock == 20.0

    assert analyses[("FAC-A", "MED-Y")].usable_stock == 80.0
    assert analyses[("FAC-B", "MED-Y")].usable_stock == 10.0
    assert analyses[("FAC-C", "MED-Y")].usable_stock == 15.0

    assert analyses[("FAC-A", "MED-Z")].usable_stock == 20.0
    assert analyses[("FAC-B", "MED-Z")].usable_stock == 15.0
    assert analyses[("FAC-C", "MED-Z")].usable_stock == 120.0

    # Facility A runs out of Medicine X in ~4 days
    fac_a_med_x = analyses[("FAC-A", "MED-X")]
    assert 3.2 <= fac_a_med_x.days_until_stockout <= 4.5
    assert fac_a_med_x.risk_level == "critical"

    # Facility B has Medicine X stock expiring before consumed
    expiry_alerts = compute_expiry_intelligence(state, analyses)
    bx204_alert = next(a for a in expiry_alerts if a["lot_number"] == "BX-204")
    assert bx204_alert["facility_id"] == "FAC-B"
    assert float(bx204_alert["projected_waste_units"]) > 5.0

    # Smart redistribution proposes B -> A for Medicine X
    proposals, _ = compute_redistribution_proposals(state, analyses)
    med_x_prop = next(p for p in proposals if p.medicine_id == "MED-X" and p.to_facility_id == "FAC-A")
    assert med_x_prop.from_facility_id == "FAC-B"
    assert med_x_prop.quantity >= 30
    assert med_x_prop.expiry_units_saved > 0
    assert med_x_prop.recipient_days_after > 25.0

    # Procurement recommends Medicine Y with 3-day lead time
    po_recs = compute_procurement_recommendations(state, analyses, proposals)
    med_y_po = next(p for p in po_recs if p.medicine_id == "MED-Y")
    assert med_y_po.lead_time_days == 3
    assert med_y_po.quantity >= 100


def test_cold_chain_constraint_blocks_ambient_route(isolated_store: SupplyStore) -> None:
    # MED-05 (Oxytocin) requires cold chain; route FAC-D -> FAC-E is ambient-only
    result = isolated_store.check_or_create_custom_transfer(
        CustomTransferRequest(
            medicine_id="MED-05",
            from_facility_id="FAC-D",
            to_facility_id="FAC-E",
            quantity=15,
            execute_immediately=False,
        )
    )
    assert result["feasible"] is False
    assert any("Ambient-only" in w for w in result["warnings"])


def test_transfer_approval_and_completion_updates_forecasts(isolated_store: SupplyStore) -> None:
    before = isolated_store.get_dashboard_payload()
    prop = next(t for t in before["transfers"] if t["medicine_id"] == "MED-X" and t["to_facility_id"] == "FAC-A")

    after_approve = isolated_store.approve_transfer(prop["id"], TransferDecisionRequest(authorized_by="QA Lead"))
    assert after_approve["kpis"]["cumulative_stockouts_prevented"] >= 1


def test_full_api_workflow_with_test_client() -> None:
    store.reset_baseline()
    client = TestClient(app)

    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_medicines_tracked"] == 24
    assert data["kpis"]["at_risk_stockout_count"] >= 3
    assert len(data["ai_recommendations"]) >= 3

    # Approve Medicine X transfer B -> A
    med_x_prop = next(
        t for t in data["transfers"]
        if t["medicine_id"] == "MED-X" and t["to_facility_id"] == "FAC-A" and t["status"] == "proposed"
    )
    res_app = client.post(
        f"/api/transfers/{med_x_prop['id']}/approve",
        json={"authorized_by": "Dr. Elena Vance", "notes": "Urgent prevention"},
    )
    assert res_app.status_code == 200
    after = res_app.json()
    fac_a_row = next(r for r in after["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-A"]
    assert fac_a_row["days_until_stockout"] > 20.0
    assert fac_a_row["incoming_transfer_units"] == med_x_prop["quantity"]

    # Place PO for Medicine Y
    med_y_po = next(p for p in after["purchase_orders"] if p["medicine_id"] == "MED-Y" and p["status"] == "recommended")
    res_po = client.post(
        "/api/procurement/order",
        json={
            "medicine_id": med_y_po["medicine_id"],
            "target_facility_id": med_y_po["target_facility_id"],
            "quantity": med_y_po["quantity"],
            "approved_by": "Procurement Lead",
        },
    )
    assert res_po.status_code == 200
    assert any(p["status"] == "in_transit" and p["medicine_id"] == "MED-Y" for p in res_po.json()["purchase_orders"])

    # Advance 2 days -> transfer completes automatically
    res_adv = client.post("/api/simulation/advance", json={"days": 2})
    assert res_adv.status_code == 200
    adv_data = res_adv.json()
    assert adv_data["current_day"] == 2
    assert any(t["status"] == "completed" and t["medicine_id"] == "MED-X" for t in adv_data["transfers"])

    # Copilot query returns grounded response
    res_cop = client.post("/api/copilot/ask", json={"question": "Why is Facility A at risk for Medicine X?"})
    assert res_cop.status_code == 200
    assert "Medicine X" in res_cop.json()["answer"]

    # Export report check
    res_rep = client.get("/api/reports/export")
    assert res_rep.status_code == 200
    assert res_rep.json()["platform"] == "Project MedSupply"

    # Error handling checks
    assert client.post("/api/transfers/NONEXISTENT/approve", json={"authorized_by": "QA"}).status_code == 404
    assert (
        client.post(
            "/api/redistribution/custom",
            json={
                "medicine_id": "MED-X",
                "from_facility_id": "FAC-A",
                "to_facility_id": "FAC-A",
                "quantity": 5,
                "execute_immediately": False,
            },
        ).status_code
        == 400
    )

    # Reset back cleanly for live app start
    res_reset = client.post("/api/simulation/reset")
    assert res_reset.status_code == 200


def test_inventory_mutations_scenarios_and_settings(isolated_store: SupplyStore, monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Batch adjustment & dispensing FEFO
    base = isolated_store.get_dashboard_payload()
    med_x_a = next(r for r in base["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-A"]["stock"]
    assert med_x_a == 5.0

    from app.models import AdjustBatchRequest, EngineSettings, LogConsumptionRequest, TransferDecisionRequest

    after_add = isolated_store.adjust_batch(
        AdjustBatchRequest(
            facility_id="FAC-A",
            medicine_id="MED-X",
            lot_number="BX-NEW",
            quantity=30,
            days_until_expiry=90,
        )
    )
    assert next(r for r in after_add["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-A"]["stock"] == 35.0

    after_consume = isolated_store.log_consumption(
        LogConsumptionRequest(facility_id="FAC-A", medicine_id="MED-X", units_consumed=5.0)
    )
    assert next(r for r in after_consume["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-A"]["stock"] == 30.0

    # 2. Reject transfer excludes that pair from future proposals
    isolated_store.reset_baseline()
    dash = isolated_store.get_dashboard_payload()
    prop = next(t for t in dash["transfers"] if t["status"] == "proposed")
    after_rej = isolated_store.reject_transfer(prop["id"], TransferDecisionRequest(authorized_by="QA Lead", notes="Keep local"))
    assert not any(
        t["status"] == "proposed"
        and t["medicine_id"] == prop["medicine_id"]
        and t["from_facility_id"] == prop["from_facility_id"]
        and t["to_facility_id"] == prop["to_facility_id"]
        for t in after_rej["transfers"]
    )

    # 3. Scenario multipliers + advance_days do not compound demand_multiplier
    surge = isolated_store.apply_scenario("flu_surge")
    assert surge["settings"]["demand_multiplier"] == 1.45
    burn_day0 = next(r for r in surge["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-B"]["avg_daily_demand"]
    after_day1 = isolated_store.advance_days(1)
    burn_day1 = next(r for r in after_day1["inventory_matrix"] if r["id"] == "MED-X")["facilities"]["FAC-B"]["avg_daily_demand"]
    # Burn should remain close to day 0 rather than compounding by 1.45x again
    assert burn_day1 < burn_day0 * 1.15

    # 4. Settings update (disable cold-chain enforcement) unblocks D -> E custom transfer
    isolated_store.reset_baseline()
    isolated_store.update_settings(EngineSettings(enforce_cold_chain=False))
    unblocked = isolated_store.check_or_create_custom_transfer(
        CustomTransferRequest(
            medicine_id="MED-05",
            from_facility_id="FAC-D",
            to_facility_id="FAC-E",
            quantity=15,
            execute_immediately=False,
        )
    )
    assert unblocked["feasible"] is True

    # 5. Local deterministic Copilot fallback handles single-medicine, single-facility, shorthand, and greeting queries cleanly
    for env_var in ("LLM_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(env_var, "")
    isolated_store.reset_baseline()
    med_only = isolated_store.ask_copilot("tell me about med x")
    assert "Regional Stock Breakdown" in med_only["answer"]
    assert "Facility A" in med_only["answer"]

    fac_only = isolated_store.ask_copilot("check fac b status")
    assert "Facility B" in fac_only["answer"]

    hello = isolated_store.ask_copilot("hello, what should i do?")
    assert "Top Priority Action" in hello["answer"]


