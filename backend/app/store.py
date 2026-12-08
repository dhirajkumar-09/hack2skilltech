"""Stateful simulation repository with JSON persistence and real-time AI recalculation."""

from __future__ import annotations

import json
import logging
import threading
import uuid
from pathlib import Path
from typing import Any

from app.engine import (
    CellAnalysis,
    analyze_network,
    answer_copilot_question,
    build_ai_recommendations,
    compute_expiry_intelligence,
    compute_procurement_recommendations,
    compute_redistribution_proposals,
    forecast_consumption,
)
from app.llm import query_gemini_with_context
from app.models import (
    AdjustBatchRequest,
    AuditActionType,
    AuditLogEntry,
    CustomTransferRequest,
    EngineSettings,
    InventoryBatch,
    LogConsumptionRequest,
    Medicine,
    PlaceOrderRequest,
    PurchaseOrderRecord,
    SimulationState,
    TransferDecisionRequest,
    TransferRecord,
)
from app.seed import build_initial_state


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "state.json"
LOGGER = logging.getLogger("medsupply.store")


class SupplyStore:
    """Thread-safe store coordinating inventory state, audit trail, and AI engine outputs."""

    def __init__(self, data_path: Path = DATA_PATH) -> None:
        self._lock = threading.RLock()
        self._data_path = data_path
        self._state = self._load_or_init()

    def _load_or_init(self) -> SimulationState:
        if self._data_path.exists():
            try:
                raw = json.loads(self._data_path.read_text(encoding="utf-8"))
                return SimulationState.model_validate(raw)
            except (OSError, ValueError) as exc:
                LOGGER.warning("Corrupt or unreadable state file %s (%s); reinitializing baseline.", self._data_path, type(exc).__name__)
        state = build_initial_state()
        self._persist(state)
        return state

    def _persist(self, state: SimulationState) -> None:
        self._data_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._data_path.with_suffix(".json.tmp")
        tmp_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
        tmp_path.replace(self._data_path)

    def _next_audit(
        self,
        action_type: AuditActionType,
        actor: str,
        summary: str,
        details: str,
        impact_value: float | None = None,
    ) -> None:
        hour = 8 + (len(self._state.audit_log) % 10)
        entry = AuditLogEntry(
            id=f"AUD-{uuid.uuid4().hex[:6].upper()}",
            day=self._state.current_day,
            timestamp=f"Day {self._state.current_day} · {hour:02d}:{(len(self._state.audit_log)*13)%60:02d}",
            action_type=action_type,
            actor=actor,
            summary=summary,
            details=details,
            impact_value=impact_value,
        )
        self._state.audit_log.insert(0, entry)
        self._state.audit_log = self._state.audit_log[:80]

    def _credit_transfer_delivery(self, tr: TransferRecord, med: Medicine) -> None:
        """Credit an in-transit transfer's batches into the recipient facility inventory."""
        elapsed = max(0, self._state.current_day - tr.created_day)
        exp_days = max(10, 26 - elapsed) if tr.expiry_units_saved > 0 else 65
        self._state.batches.append(
            InventoryBatch(
                id=f"BAT-{uuid.uuid4().hex[:6].upper()}",
                facility_id=tr.to_facility_id,
                medicine_id=tr.medicine_id,
                lot_number=tr.lot_number.split(" ")[0],
                quantity=float(tr.quantity),
                days_until_expiry=exp_days,
                unit_cost=med.unit_cost,
                received_day=self._state.current_day,
            )
        )
        tr.status = "completed"

    def _credit_po_receipt(self, po: PurchaseOrderRecord, med: Medicine) -> None:
        """Check a delivered purchase order into the target facility with fresh 180-day shelf life."""
        self._state.batches.append(
            InventoryBatch(
                id=f"BAT-{uuid.uuid4().hex[:6].upper()}",
                facility_id=po.target_facility_id,
                medicine_id=po.medicine_id,
                lot_number=f"PO-{po.id[-4:]}",
                quantity=float(po.quantity),
                days_until_expiry=180,
                unit_cost=med.unit_cost,
                received_day=self._state.current_day,
            )
        )
        po.status = "received"

    def _compute_snapshot(self) -> dict[str, Any]:
        analyses = analyze_network(self._state)
        expiry_alerts = compute_expiry_intelligence(self._state, analyses)
        proposals, constraint_notes = compute_redistribution_proposals(self._state, analyses)
        po_recs = compute_procurement_recommendations(self._state, analyses, proposals)
        ai_cards = build_ai_recommendations(self._state, analyses, proposals, po_recs, expiry_alerts)
        return {
            "analyses": analyses,
            "expiry_alerts": expiry_alerts,
            "proposals": proposals,
            "constraint_notes": constraint_notes,
            "po_recs": po_recs,
            "ai_cards": ai_cards,
        }

    def _build_forecast_series(
        self,
        analyses: dict[tuple[str, str], CellAnalysis],
        fac_map: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        forecast_series: dict[str, dict[str, Any]] = {}
        for med in self._state.medicines:
            med_cells = [analyses[(f.id, med.id)] for f in self._state.facilities]
            focus_cell = min(med_cells, key=lambda c: c.days_until_stockout)
            focus_fac = fac_map[focus_cell.facility_id]
            forecast_series[med.id] = {
                "medicine_id": med.id,
                "display_name": med.display_name,
                "generic_name": med.generic_name,
                "focus_facility_id": focus_fac.id,
                "focus_facility_code": focus_fac.code,
                "days_until_stockout": focus_cell.days_until_stockout,
                "risk_level": focus_cell.risk_level,
                "trajectory_with_action": focus_cell.trajectory_with_action,
                "trajectory_without_action": focus_cell.trajectory_without_action,
                "per_facility": {
                    f.id: {
                        "facility_code": f.code,
                        "facility_name": f.name,
                        "current_stock": analyses[(f.id, med.id)].usable_stock,
                        "avg_daily_demand": analyses[(f.id, med.id)].avg_daily_demand,
                        "days_until_stockout": analyses[(f.id, med.id)].days_until_stockout,
                        "risk_level": analyses[(f.id, med.id)].risk_level,
                        "trajectory_with_action": analyses[(f.id, med.id)].trajectory_with_action,
                        "trajectory_without_action": analyses[(f.id, med.id)].trajectory_without_action,
                    }
                    for f in self._state.facilities
                },
            }
        return forecast_series

    def _build_facility_nodes(
        self,
        analyses: dict[tuple[str, str], CellAnalysis],
        med_map: dict[str, Medicine],
    ) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = []
        high_days = self._state.settings.stockout_high_days
        for f in self._state.facilities:
            f_cells = [analyses[(f.id, m.id)] for m in self._state.medicines]
            critical_count = sum(1 for c in f_cells if c.days_until_stockout <= high_days)
            surplus_units = sum(int(round(c.usable_stock)) for c in f_cells if c.days_until_stockout >= 22.0 and c.usable_stock >= 80)
            total_units = sum(int(round(c.usable_stock)) for c in f_cells)
            exp_waste = sum(c.projected_waste_units for c in f_cells)
            worst_cell = min(f_cells, key=lambda c: c.days_until_stockout)
            max_surplus_cell = max(f_cells, key=lambda c: c.usable_stock)
            node_status = (
                "at_risk"
                if worst_cell.days_until_stockout <= high_days
                else ("surplus" if surplus_units > 0 or exp_waste >= 5 else "balanced")
            )
            nodes.append(
                {
                    **f.model_dump(),
                    "status": node_status,
                    "total_units": total_units,
                    "critical_count": critical_count,
                    "projected_waste_units": round(exp_waste, 1),
                    "worst_cell": {
                        "medicine_id": worst_cell.medicine_id,
                        "medicine_name": med_map[worst_cell.medicine_id].display_name,
                        "stock": worst_cell.usable_stock,
                        "days_until_stockout": worst_cell.days_until_stockout,
                    },
                    "top_surplus_cell": {
                        "medicine_id": max_surplus_cell.medicine_id,
                        "medicine_name": med_map[max_surplus_cell.medicine_id].display_name,
                        "stock": max_surplus_cell.usable_stock,
                        "days_until_stockout": max_surplus_cell.days_until_stockout,
                    },
                }
            )
        return nodes

    def _build_inventory_matrix(self, analyses: dict[tuple[str, str], CellAnalysis]) -> list[dict[str, Any]]:
        batches_by_cell: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for b in sorted(self._state.batches, key=lambda x: x.days_until_expiry):
            if b.quantity > 0:
                batches_by_cell.setdefault((b.facility_id, b.medicine_id), []).append(b.model_dump())

        matrix: list[dict[str, Any]] = []
        for m in self._state.medicines:
            row_facilities: dict[str, dict[str, Any]] = {}
            for f in self._state.facilities:
                c = analyses[(f.id, m.id)]
                row_facilities[f.id] = {
                    "facility_id": f.id,
                    "facility_code": f.code,
                    "stock": c.usable_stock,
                    "avg_daily_demand": c.avg_daily_demand,
                    "trend_pct_7d": c.trend_pct_7d,
                    "safety_stock": c.safety_stock,
                    "reorder_point": c.reorder_point,
                    "days_until_stockout": c.days_until_stockout,
                    "risk_level": c.risk_level,
                    "expiring_soon_units": c.expiring_soon_units,
                    "projected_waste_units": c.projected_waste_units,
                    "earliest_expiry_days": c.earliest_expiry_days,
                    "incoming_transfer_units": c.incoming_transfer_units,
                    "incoming_po_units": c.incoming_po_units,
                    "batches": batches_by_cell.get((f.id, m.id), []),
                }
            matrix.append(
                {
                    **m.model_dump(),
                    "total_network_stock": round(sum(row_facilities[f.id]["stock"] for f in self._state.facilities), 1),
                    "facilities": row_facilities,
                }
            )
        return matrix

    def _build_kpis(
        self,
        analyses: dict[tuple[str, str], CellAnalysis],
        proposals: list[TransferRecord],
        po_recs: list[PurchaseOrderRecord],
        expiry_alerts: list[dict[str, Any]],
    ) -> dict[str, Any]:
        at_risk_cells = [c for c in analyses.values() if c.days_until_stockout <= self._state.settings.stockout_high_days]
        expiring_batches = [
            b for b in self._state.batches
            if b.quantity > 0 and 0 < b.days_until_expiry <= self._state.settings.expiry_warning_days
        ]
        active_in_transit = [t for t in self._state.transfers if t.status in ("approved", "in_transit")]
        return {
            "total_medicines_tracked": len(self._state.medicines),
            "total_units_network": int(round(sum(b.quantity for b in self._state.batches if b.quantity > 0))),
            "at_risk_stockout_count": len({c.medicine_id for c in at_risk_cells}),
            "at_risk_facility_alerts": len(at_risk_cells),
            "expiring_soon_count": len(expiring_batches),
            "projected_waste_units": round(sum(float(a["projected_waste_units"]) for a in expiry_alerts), 1),
            "waste_financial_risk": round(sum(float(a["waste_value"]) for a in expiry_alerts), 2),
            "suggested_transfers_count": len(proposals),
            "suggested_transfer_units": sum(p.quantity for p in proposals),
            "active_in_transit_count": len(active_in_transit),
            "recommended_po_count": len(po_recs),
            "cumulative_stockouts_prevented": self._state.cumulative_stockouts_prevented,
            "cumulative_expiry_units_saved": self._state.cumulative_expiry_units_saved,
            "cumulative_cost_savings": round(self._state.cumulative_cost_savings, 2),
        }

    def get_dashboard_payload(self) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            analyses: dict[tuple[str, str], CellAnalysis] = snap["analyses"]
            proposals: list[TransferRecord] = snap["proposals"]
            po_recs: list[PurchaseOrderRecord] = snap["po_recs"]
            expiry_alerts: list[dict[str, Any]] = snap["expiry_alerts"]

            fac_map = {f.id: f for f in self._state.facilities}
            med_map = {m.id: m for m in self._state.medicines}
            all_transfers = proposals + [t for t in self._state.transfers if t.status != "proposed"]

            return {
                "current_day": self._state.current_day,
                "scenario_name": self._state.scenario_name,
                "settings": self._state.settings.model_dump(),
                "kpis": self._build_kpis(analyses, proposals, po_recs, expiry_alerts),
                "facilities": self._build_facility_nodes(analyses, med_map),
                "routes": [r.model_dump() for r in self._state.routes],
                "medicines": [m.model_dump() for m in self._state.medicines],
                "inventory_matrix": self._build_inventory_matrix(analyses),
                "forecast_series": self._build_forecast_series(analyses, fac_map),
                "ai_recommendations": snap["ai_cards"],
                "expiry_alerts": expiry_alerts,
                "transfers": [t.model_dump() for t in all_transfers],
                "constraint_notes": snap["constraint_notes"],
                "purchase_orders": [p.model_dump() for p in (po_recs + self._state.purchase_orders)],
                "audit_log": [a.model_dump() for a in self._state.audit_log],
            }

    def get_predictions_detail(self, facility_id: str, medicine_id: str) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            cell = snap["analyses"].get((facility_id, medicine_id))
            if not cell:
                raise KeyError("Invalid facility or medicine id")
            cons = next(
                (c.daily_history for c in self._state.consumption if c.facility_id == facility_id and c.medicine_id == medicine_id),
                [1.0] * 30,
            )
            fcast = forecast_consumption(cons, self._state.settings)
            med = next(m for m in self._state.medicines if m.id == medicine_id)
            fac = next(f for f in self._state.facilities if f.id == facility_id)
            return {
                "facility": fac.model_dump(),
                "medicine": med.model_dump(),
                "historical_30d": cons,
                "ewma_daily": fcast.ewma_daily,
                "avg_7d": fcast.avg_7d,
                "avg_21d": fcast.avg_21d,
                "trend_pct_7d": fcast.trend_pct_7d,
                "volatility": fcast.volatility,
                "safety_stock": cell.safety_stock,
                "reorder_point": cell.reorder_point,
                "current_stock": cell.usable_stock,
                "days_until_stockout": cell.days_until_stockout,
                "days_until_stockout_no_action": cell.days_until_stockout_no_action,
                "risk_level": cell.risk_level,
                "projected_waste_units": cell.projected_waste_units,
                "trajectory_with_action": cell.trajectory_with_action,
                "trajectory_without_action": cell.trajectory_without_action,
            }

    def _deduct_fefo_batches(
        self,
        facility_id: str,
        medicine_id: str,
        quantity: float,
        recip_daily_burn: float = 1.5,
    ) -> list[tuple[InventoryBatch, float]]:
        """Deduct units from donor batches using FEFO while avoiding transferring units recipient can't consume before expiry."""
        donor_batches = sorted(
            [
                b
                for b in self._state.batches
                if b.facility_id == facility_id and b.medicine_id == medicine_id and b.quantity > 0
            ],
            key=lambda x: x.days_until_expiry,
        )
        taken: list[tuple[InventoryBatch, float]] = []
        remaining = float(quantity)
        cum_days = 0.0

        for b in donor_batches:
            if remaining <= 0:
                break
            max_consumable = max(1.0, (b.days_until_expiry - cum_days) * max(0.3, recip_daily_burn))
            cap = min(b.quantity, remaining, max_consumable if b.days_until_expiry <= 35 else remaining)
            take = round(cap, 1)
            if take <= 0:
                continue
            b.quantity = round(b.quantity - take, 1)
            remaining = round(remaining - take, 1)
            cum_days += take / max(0.3, recip_daily_burn)
            taken.append((b, take))

        # If remaining still > 0 (fallback longest shelf-life batches)
        if remaining > 0:
            for b in reversed(donor_batches):
                if remaining <= 0:
                    break
                if b.quantity <= 0:
                    continue
                take = min(b.quantity, remaining)
                b.quantity = round(b.quantity - take, 1)
                remaining = round(remaining - take, 1)
                taken.append((b, take))

        self._state.batches = [b for b in self._state.batches if b.quantity > 0.05]
        return taken

    def approve_transfer(self, transfer_id: str, req: TransferDecisionRequest) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            proposals: list[TransferRecord] = snap["proposals"]
            prop = next((p for p in proposals if p.id == transfer_id), None)
            if not prop:
                raise KeyError(f"Proposal {transfer_id} not found or already actioned")

            recip_cell = snap["analyses"][(prop.to_facility_id, prop.medicine_id)]
            med = next(m for m in self._state.medicines if m.id == prop.medicine_id)
            from_fac = next(f for f in self._state.facilities if f.id == prop.from_facility_id)
            to_fac = next(f for f in self._state.facilities if f.id == prop.to_facility_id)

            taken_lots = self._deduct_fefo_batches(
                prop.from_facility_id,
                prop.medicine_id,
                prop.quantity,
                recip_cell.avg_daily_demand,
            )

            # Create active in-transit record (ETA = current_day + 1, or immediate delivery option)
            approved_record = prop.model_copy(
                update={
                    "id": f"TRF-{uuid.uuid4().hex[:6].upper()}",
                    "status": "in_transit",
                    "eta_day": self._state.current_day + 1,
                    "authorized_by": req.authorized_by,
                    "notes": req.notes or f"Authorized FEFO dispatch ({len(taken_lots)} lot(s))",
                }
            )
            # Store lot breakdown inside notes for delivery completion
            self._state.transfers.insert(0, approved_record)

            # Temporarily store transferred lots on target as pending or credit upon completion;
            # Note: engine already adds in_transit transfer qty to recipient forecast!
            # We also track lot metadata in state for delivery completion:
            self._state.cumulative_stockouts_prevented += 1 if prop.recipient_days_before <= 7 else 0
            self._state.cumulative_expiry_units_saved += prop.expiry_units_saved
            self._state.cumulative_cost_savings += prop.value_saved

            self._next_audit(
                "transfer_approved",
                req.authorized_by,
                f"Dispatched {prop.quantity} {med.unit_label} of {med.display_name} ({from_fac.code} -> {to_fac.code})",
                f"Lot {prop.lot_number} | Transit: {prop.transit_hours:.1f}h | Recipient DoS: {prop.recipient_days_before:.1f}d -> {prop.recipient_days_after:.1f}d.",
                impact_value=prop.value_saved,
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def complete_transfer(self, transfer_id: str) -> dict[str, Any]:
        with self._lock:
            tr = next((t for t in self._state.transfers if t.id == transfer_id), None)
            if not tr:
                raise KeyError(f"Transfer {transfer_id} not found")
            if tr.status not in ("approved", "in_transit"):
                return self.get_dashboard_payload()

            med = next(m for m in self._state.medicines if m.id == tr.medicine_id)
            to_fac = next(f for f in self._state.facilities if f.id == tr.to_facility_id)
            from_fac = next(f for f in self._state.facilities if f.id == tr.from_facility_id)

            self._credit_transfer_delivery(tr, med)
            self._next_audit(
                "transfer_completed",
                "Regional Logistics Courier",
                f"Delivered {tr.quantity} {med.unit_label} of {med.display_name} to {to_fac.code}",
                f"Received from {from_fac.code} ({tr.lot_number}). Cold-chain verified: {tr.cold_chain_verified}.",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def reject_transfer(self, transfer_id: str, req: TransferDecisionRequest) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            prop = next((p for p in snap["proposals"] if p.id == transfer_id), None)
            if not prop:
                raise KeyError(f"Proposal {transfer_id} not found")
            rejected = prop.model_copy(
                update={
                    "id": f"TRF-REJ-{uuid.uuid4().hex[:5].upper()}",
                    "status": "rejected",
                    "authorized_by": req.authorized_by,
                    "notes": req.notes or "Declined by pharmacy coordinator",
                }
            )
            self._state.transfers.insert(0, rejected)
            med = next(m for m in self._state.medicines if m.id == prop.medicine_id)
            self._next_audit(
                "transfer_rejected",
                req.authorized_by,
                f"Declined transfer of {prop.quantity} {med.display_name}",
                req.notes or "Coordinator elected to retain local buffer or fulfill via vendor PO.",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def check_or_create_custom_transfer(self, req: CustomTransferRequest) -> dict[str, Any]:
        with self._lock:
            if req.from_facility_id == req.to_facility_id:
                raise ValueError("Donor and recipient facilities must be different.")
            snap = self._compute_snapshot()
            analyses: dict[tuple[str, str], CellAnalysis] = snap["analyses"]
            med = next(m for m in self._state.medicines if m.id == req.medicine_id)
            donor_fac = next(f for f in self._state.facilities if f.id == req.from_facility_id)
            recip_fac = next(f for f in self._state.facilities if f.id == req.to_facility_id)
            route = next(
                (r for r in self._state.routes if r.from_facility_id == req.from_facility_id and r.to_facility_id == req.to_facility_id),
                None,
            )
            if not route:
                raise ValueError("No connected supply route exists between these facilities.")

            donor_cell = analyses[(donor_fac.id, med.id)]
            recip_cell = analyses[(recip_fac.id, med.id)]
            transit_days = route.transit_hours / 24.0
            donor_after_days = (donor_cell.usable_stock - req.quantity) / max(0.2, donor_cell.avg_daily_demand)
            recip_after_days = (recip_cell.usable_stock + req.quantity) / max(0.2, recip_cell.avg_daily_demand)

            cold_ok = (not med.cold_chain_required) or (not self._state.settings.enforce_cold_chain) or route.cold_chain_capable
            stock_ok = req.quantity <= donor_cell.usable_stock
            buffer_ok = donor_after_days >= 7.0
            cap_ok = req.quantity <= route.max_units_per_trip
            transit_ok = transit_days < max(0.5, recip_cell.days_until_stockout)

            checks = [
                {"name": "Available Donor Stock", "passed": stock_ok, "detail": f"{donor_cell.usable_stock:.0f} units on hand vs {req.quantity} requested"},
                {"name": "Cold-Chain Route", "passed": cold_ok, "detail": "2-8C capable" if route.cold_chain_capable else "Ambient-only corridor (Blocks cold-chain)"},
                {"name": "Donor Safety Buffer", "passed": buffer_ok, "detail": f"{donor_fac.code} keeps {max(0, donor_after_days):.1f}d coverage"},
                {"name": "Transit Window", "passed": transit_ok, "detail": f"{route.transit_hours:.1f}h transit vs {recip_cell.days_until_stockout:.1f}d stockout"},
                {"name": "Courier Capacity", "passed": cap_ok, "detail": f"Max {route.max_units_per_trip} units/trip"},
            ]
            feasible = cold_ok and stock_ok and cap_ok

            if req.execute_immediately:
                if not feasible:
                    raise ValueError("Cannot execute transfer: cold-chain, stock, or capacity constraint violated.")
                self._deduct_fefo_batches(donor_fac.id, med.id, req.quantity, recip_cell.avg_daily_demand)
                tr = TransferRecord(
                    id=f"TRF-{uuid.uuid4().hex[:6].upper()}",
                    medicine_id=med.id,
                    from_facility_id=donor_fac.id,
                    to_facility_id=recip_fac.id,
                    batch_id="CUSTOM-FEFO",
                    lot_number="FEFO-SPLIT",
                    quantity=req.quantity,
                    distance_km=route.distance_km,
                    transit_hours=route.transit_hours,
                    cold_chain_verified=med.cold_chain_required and route.cold_chain_capable,
                    estimated_transfer_cost=round(route.transfer_cost_base + req.quantity * route.cost_per_unit, 2),
                    recipient_days_before=recip_cell.days_until_stockout,
                    recipient_days_after=round(recip_after_days, 1),
                    expiry_units_saved=0,
                    value_saved=round(req.quantity * med.unit_cost * med.emergency_surcharge_pct, 2),
                    ai_confidence=89.0,
                    utility_score=75.0,
                    status="in_transit",
                    explanation=f"Custom authorized transfer of {req.quantity} {med.unit_label} from {donor_fac.code} to {recip_fac.code}.",
                    causal_factors=[f"Manual dispatch by {req.authorized_by}. Increases {recip_fac.code} coverage to {recip_after_days:.1f}d."],
                    constraint_checks=checks,
                    created_day=self._state.current_day,
                    eta_day=self._state.current_day + 1,
                    authorized_by=req.authorized_by,
                )
                self._state.transfers.insert(0, tr)
                self._next_audit(
                    "transfer_approved",
                    req.authorized_by,
                    f"Custom Transfer Dispatched: {req.quantity} {med.display_name} ({donor_fac.code} -> {recip_fac.code})",
                    f"Extends {recip_fac.code} coverage from {recip_cell.days_until_stockout:.1f}d to {recip_after_days:.1f}d.",
                )
                self._persist(self._state)

            return {
                "feasible": feasible,
                "warnings": [c["detail"] for c in checks if not c["passed"]],
                "checks": checks,
                "donor_days_after": round(max(0.0, donor_after_days), 1),
                "recipient_days_before": recip_cell.days_until_stockout,
                "recipient_days_after": round(recip_after_days, 1),
                "estimated_cost": round(route.transfer_cost_base + req.quantity * route.cost_per_unit, 2),
                "transit_hours": route.transit_hours,
                "dashboard": self.get_dashboard_payload() if req.execute_immediately else None,
            }

    def place_order(self, req: PlaceOrderRequest) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            med = next(m for m in self._state.medicines if m.id == req.medicine_id)
            fac = next(f for f in self._state.facilities if f.id == req.target_facility_id)
            cell = snap["analyses"][(fac.id, med.id)]
            eff_lead_time = max(1, int(round(med.lead_time_days * self._state.settings.lead_time_multiplier)))
            est_cost = round(req.quantity * med.unit_cost, 2)

            po = PurchaseOrderRecord(
                id=f"PO-{uuid.uuid4().hex[:6].upper()}",
                medicine_id=med.id,
                target_facility_id=fac.id,
                quantity=req.quantity,
                lead_time_days=eff_lead_time,
                estimated_cost=est_cost,
                urgency="emergency" if cell.days_until_stockout <= eff_lead_time + 2 else "high",
                status="in_transit",
                reorder_point=cell.reorder_point,
                net_regional_stock=cell.usable_stock,
                stockout_if_not_ordered_days=cell.days_until_stockout,
                explanation=f"Ordered {req.quantity} {med.unit_label} of {med.display_name} for {fac.code} (ETA: Day {self._state.current_day + eff_lead_time}).",
                causal_factors=[f"Approved by {req.approved_by}. Lead time {eff_lead_time}d."],
                created_day=self._state.current_day,
                eta_day=self._state.current_day + eff_lead_time,
                approved_by=req.approved_by,
            )
            self._state.purchase_orders.insert(0, po)
            self._next_audit(
                "po_placed",
                req.approved_by,
                f"Placed PO {po.id}: {req.quantity} {med.display_name} -> {fac.code}",
                f"Est. cost ${est_cost:,.2f} | Lead time {eff_lead_time} days (ETA Day {po.eta_day}).",
                impact_value=est_cost,
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def receive_order(self, po_id: str) -> dict[str, Any]:
        with self._lock:
            po = next((p for p in self._state.purchase_orders if p.id == po_id), None)
            if not po:
                raise KeyError(f"Purchase order {po_id} not found")
            if po.status == "received":
                return self.get_dashboard_payload()

            med = next(m for m in self._state.medicines if m.id == po.medicine_id)
            fac = next(f for f in self._state.facilities if f.id == po.target_facility_id)
            self._credit_po_receipt(po, med)
            self._next_audit(
                "po_received",
                "Central Receiving Pharmacy",
                f"Received {po.quantity} {med.display_name} at {fac.code}",
                f"Purchase Order {po.id} checked into inventory (+180d shelf life).",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def adjust_batch(self, req: AdjustBatchRequest) -> dict[str, Any]:
        with self._lock:
            med = next(m for m in self._state.medicines if m.id == req.medicine_id)
            fac = next(f for f in self._state.facilities if f.id == req.facility_id)
            existing = next(
                (
                    b
                    for b in self._state.batches
                    if b.facility_id == req.facility_id
                    and b.medicine_id == req.medicine_id
                    and b.lot_number.upper() == req.lot_number.upper()
                ),
                None,
            )
            if existing:
                existing.quantity = float(req.quantity)
                existing.days_until_expiry = req.days_until_expiry
            elif req.quantity > 0:
                self._state.batches.append(
                    InventoryBatch(
                        id=f"BAT-{uuid.uuid4().hex[:6].upper()}",
                        facility_id=req.facility_id,
                        medicine_id=req.medicine_id,
                        lot_number=req.lot_number.upper(),
                        quantity=float(req.quantity),
                        days_until_expiry=req.days_until_expiry,
                        unit_cost=med.unit_cost,
                        received_day=self._state.current_day,
                    )
                )
            self._state.batches = [b for b in self._state.batches if b.quantity > 0]
            self._next_audit(
                "inventory_adjusted",
                "Pharmacy Inventory Manager",
                f"Updated {med.display_name} at {fac.code} ({req.lot_number.upper()}: {req.quantity:.0f} units, {req.days_until_expiry}d exp)",
                "Digital inventory record updated and AI forecasts recalculated.",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def log_consumption(self, req: LogConsumptionRequest) -> dict[str, Any]:
        with self._lock:
            med = next(m for m in self._state.medicines if m.id == req.medicine_id)
            fac = next(f for f in self._state.facilities if f.id == req.facility_id)
            series = next(
                (c for c in self._state.consumption if c.facility_id == req.facility_id and c.medicine_id == req.medicine_id),
                None,
            )
            if series:
                series.daily_history = (series.daily_history[1:] + [round(req.units_consumed, 2)])
            self._deduct_fefo_batches(req.facility_id, req.medicine_id, req.units_consumed)
            self._next_audit(
                "consumption_logged",
                f"{fac.code} Pharmacy Dispensing",
                f"Dispensed {req.units_consumed:.1f} {med.unit_label} of {med.display_name} at {fac.code}",
                "FEFO batch inventory deducted and consumption history updated.",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def advance_days(self, days: int) -> dict[str, Any]:
        with self._lock:
            expired_total = 0.0
            delivered_transfers = 0
            delivered_pos = 0

            for _ in range(days):
                self._state.current_day += 1
                analyses = analyze_network(self._state)

                # 1. Auto-deliver due transfers & POs
                med_map = {m.id: m for m in self._state.medicines}
                for tr in self._state.transfers:
                    if tr.status in ("approved", "in_transit") and (tr.eta_day or 0) <= self._state.current_day:
                        self._credit_transfer_delivery(tr, med_map[tr.medicine_id])
                        delivered_transfers += 1

                for po in self._state.purchase_orders:
                    if po.status in ("ordered", "in_transit") and (po.eta_day or 0) <= self._state.current_day:
                        self._credit_po_receipt(po, med_map[po.medicine_id])
                        delivered_pos += 1

                # 2. Age batches and expire overdue stock
                next_batches: list[InventoryBatch] = []
                for b in self._state.batches:
                    b.days_until_expiry -= 1
                    if b.days_until_expiry <= 0:
                        expired_total += b.quantity
                    elif b.quantity > 0:
                        next_batches.append(b)
                self._state.batches = next_batches

                # 3. Consume daily forecasted demand from every facility-medicine pair via FEFO
                mult = max(0.1, self._state.settings.demand_multiplier)
                for series in self._state.consumption:
                    cell = analyses.get((series.facility_id, series.medicine_id))
                    burn = cell.avg_daily_demand if cell else 1.0
                    self._deduct_fefo_batches(series.facility_id, series.medicine_id, burn, burn)
                    # Store baseline-normalized consumption so demand_multiplier doesn't compound across days
                    series.daily_history = series.daily_history[1:] + [round(burn / mult, 2)]

            self._next_audit(
                "simulation_advanced",
                "Time-Series Simulator",
                f"Simulated +{days} day(s) forward to Day {self._state.current_day}",
                f"Completed {delivered_transfers} transfer(s), received {delivered_pos} PO(s), expired {expired_total:.0f} unconsumed unit(s).",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def apply_scenario(self, scenario: str) -> dict[str, Any]:
        with self._lock:
            if scenario == "baseline":
                return self.reset_baseline()

            self._state = build_initial_state()
            if scenario == "flu_surge":
                self._state.settings.demand_multiplier = 1.45
                self._state.settings.active_scenario = "flu_surge"
                self._state.scenario_name = "Seasonal Respiratory Surge (+45% Demand)"
                desc = "Applied +45% network-wide consumption surge across emergency and respiratory antibiotics."
            elif scenario == "supplier_disruption":
                self._state.settings.lead_time_multiplier = 2.0
                self._state.settings.active_scenario = "supplier_disruption"
                self._state.scenario_name = "Upstream Supplier Disruption (2x Lead Times)"
                desc = "Doubled vendor replenishment lead times across all medicines to stress-test safety stock and transfer resilience."
            elif scenario == "expiry_crisis":
                self._state.settings.active_scenario = "expiry_crisis"
                self._state.scenario_name = "Elevated Cold-Chain Expiry Stress Scenario"
                for b in self._state.batches:
                    if b.days_until_expiry > 20 and b.quantity >= 40:
                        b.days_until_expiry = max(14, b.days_until_expiry - 12)
                desc = "Compressed shelf-life windows on high-volume lots to evaluate FEFO expiry rescue."
            else:
                desc = "Applied scenario"

            self._next_audit("scenario_applied", "Scenario Simulator", self._state.scenario_name, desc)
            self._persist(self._state)
            return self.get_dashboard_payload()

    def update_settings(self, new_settings: EngineSettings) -> dict[str, Any]:
        with self._lock:
            self._state.settings = new_settings
            self._next_audit(
                "settings_updated",
                "Supply Chain Architect",
                "Updated AI Forecasting & Optimization Parameters",
                f"EWMA alpha={new_settings.ewma_alpha}, Z={new_settings.service_level_z}, Cold-Chain Enforce={new_settings.enforce_cold_chain}",
            )
            self._persist(self._state)
            return self.get_dashboard_payload()

    def reset_baseline(self) -> dict[str, Any]:
        with self._lock:
            self._state = build_initial_state()
            self._persist(self._state)
            return self.get_dashboard_payload()

    def ask_copilot(self, question: str) -> dict[str, Any]:
        with self._lock:
            snap = self._compute_snapshot()
            local_resp = answer_copilot_question(
                question,
                self._state,
                snap["analyses"],
                snap["proposals"],
                snap["po_recs"],
                snap["expiry_alerts"],
            )

            fac_map = {f.id: f for f in self._state.facilities}
            med_map = {m.id: m for m in self._state.medicines}
            at_risk = sorted(
                [c for c in snap["analyses"].values() if c.days_until_stockout <= 10.0],
                key=lambda c: c.days_until_stockout,
            )[:8]
            context_lines = [
                f"Current Day: {self._state.current_day} | Scenario: {self._state.scenario_name}",
                "At-Risk Inventory Cells:",
                *[
                    f"- {med_map[c.medicine_id].display_name} ({med_map[c.medicine_id].generic_name}) at {fac_map[c.facility_id].code}: "
                    f"{c.usable_stock:.0f} units, burn {c.avg_daily_demand:.2f}/day ({c.trend_pct_7d:+.1f}% 7d), "
                    f"DoS {c.days_until_stockout:.1f}d, risk {c.risk_level}"
                    for c in at_risk
                ],
                "Top Redistribution Proposals:",
                *[
                    f"- {p.quantity} {med_map[p.medicine_id].display_name}: {fac_map[p.from_facility_id].code} -> "
                    f"{fac_map[p.to_facility_id].code} ({p.transit_hours:.1f}h, saves {p.expiry_units_saved} expiring units)"
                    for p in snap["proposals"][:5]
                ],
                "Expiry Alerts:",
                *[
                    f"- Lot {a['lot_number']} ({a['medicine_name']}) at {a['facility_code']}: "
                    f"{a['projected_waste_units']}u waste risk in {a['days_until_expiry']}d"
                    for a in snap["expiry_alerts"][:5]
                ],
                "Procurement Recommendations:",
                *[
                    f"- Order {po.quantity} {med_map[po.medicine_id].display_name} to {fac_map[po.target_facility_id].code} "
                    f"(Lead Time {po.lead_time_days}d, Urgency {po.urgency})"
                    for po in snap["po_recs"][:4]
                ],
            ]

            gemini_text, meta = query_gemini_with_context(question, "\n".join(context_lines))
            if gemini_text:
                return {
                    "answer": gemini_text,
                    "highlights": local_resp["highlights"],
                    "suggested_route": local_resp["suggested_route"],
                    **meta,
                }
            return {
                **local_resp,
                **meta,
            }
