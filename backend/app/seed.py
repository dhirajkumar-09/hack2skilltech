"""Realistic deterministic simulated healthcare supply-chain dataset for Project MedSupply."""

from __future__ import annotations

import math

from app.models import (
    AuditLogEntry,
    ConsumptionSeries,
    EngineSettings,
    Facility,
    InventoryBatch,
    Medicine,
    RouteConstraint,
    SimulationState,
)
from app.seed_data import (
    FACILITY_SPECS,
    HEALTHY_PROFILES,
    MEDICINE_SPECS,
    ROUTE_SPECS,
    SPECIAL_STOCK_SPECS,
)


def _generate_history(
    base_daily: float, trend_per_day: float = 0.0, amplitude: float = 0.12, phase: float = 0.0
) -> list[float]:
    """Generate 30-day deterministic daily consumption series (oldest -> newest)."""
    values: list[float] = []
    for day_idx in range(30):
        # Smooth cyclic day-of-week + mild upward/downward trend so EWMA & slope behave authentically
        seasonal = 1.0 + amplitude * math.sin((day_idx + phase) * (2.0 * math.pi / 7.0))
        val = max(0.2, round((base_daily + trend_per_day * (day_idx - 15)) * seasonal, 2))
        values.append(val)
    return values


def _build_facilities() -> list[Facility]:
    """Construct the five regional healthcare facilities."""
    return [
        Facility(
            id=fac_id,
            code=code,
            name=name,
            facility_type=facility_type,
            region=region,
            map_x=map_x,
            map_y=map_y,
            lat=lat,
            lon=lon,
            cold_chain_storage=cold_chain,
            bed_capacity=beds,
            contact_lead=lead,
        )
        for fac_id, code, name, facility_type, region, map_x, map_y, lat, lon, cold_chain, beds, lead in FACILITY_SPECS
    ]


def _build_routes() -> list[RouteConstraint]:
    """Construct bidirectional inter-facility transfer routes with constraints."""
    routes: list[RouteConstraint] = []
    for a, b, dist, hrs, cc, cap, base_cost, per_unit in ROUTE_SPECS:
        for src, dst in ((a, b), (b, a)):
            routes.append(
                RouteConstraint(
                    id=f"RTE-{src}-{dst}",
                    from_facility_id=src,
                    to_facility_id=dst,
                    distance_km=dist,
                    transit_hours=hrs,
                    cold_chain_capable=cc,
                    max_units_per_trip=cap,
                    transfer_cost_base=base_cost,
                    cost_per_unit=per_unit,
                )
            )
    return routes


def _build_medicines() -> list[Medicine]:
    """Construct the 24 essential WHO medicine SKUs."""
    return [
        Medicine(
            id=med_id,
            sku=sku,
            display_name=display_name,
            generic_name=generic_name,
            category=category,
            unit_label=unit_label,
            criticality=criticality,
            cold_chain_required=cold_chain,
            unit_cost=unit_cost,
            lead_time_days=lead_days,
            min_order_qty=moq,
            pack_size=pack,
            is_spotlight=spotlight,
        )
        for (
            med_id,
            sku,
            display_name,
            generic_name,
            category,
            unit_label,
            criticality,
            cold_chain,
            unit_cost,
            lead_days,
            moq,
            pack,
            spotlight,
        ) in MEDICINE_SPECS
    ]


def _build_inventory_and_consumption(
    med_by_id: dict[str, Medicine], fac_ids: list[str]
) -> tuple[list[InventoryBatch], list[ConsumptionSeries]]:
    """Populate spotlight scenario stocks plus baseline consumption series across facilities."""
    batches: list[InventoryBatch] = []
    consumption: list[ConsumptionSeries] = []
    batch_seq = 100

    def append_batch(fac_id: str, med_id: str, qty: float, exp_days: int, lot: str | None = None) -> None:
        nonlocal batch_seq
        batch_seq += 1
        batches.append(
            InventoryBatch(
                id=f"BAT-{batch_seq}",
                facility_id=fac_id,
                medicine_id=med_id,
                lot_number=lot or f"LOT-{med_id[-1]}{fac_id[-1]}-{batch_seq}",
                quantity=float(qty),
                days_until_expiry=exp_days,
                unit_cost=med_by_id[med_id].unit_cost,
                received_day=-14,
            )
        )

    def append_consumption(fac_id: str, med_id: str, base_daily: float, trend: float = 0.0, phase: float = 0.0) -> None:
        consumption.append(
            ConsumptionSeries(
                facility_id=fac_id,
                medicine_id=med_id,
                daily_history=_generate_history(base_daily, trend_per_day=trend, amplitude=0.10, phase=phase),
            )
        )

    for fac_id, med_id, batch_specs, (base_daily, trend, phase) in SPECIAL_STOCK_SPECS:
        for qty, exp_days, lot in batch_specs:
            append_batch(fac_id, med_id, qty, exp_days, lot)
        append_consumption(fac_id, med_id, base_daily=base_daily, trend=trend, phase=phase)

    for idx, (med_id, qtys, burns) in enumerate(HEALTHY_PROFILES):
        for f_idx, fac_id in enumerate(fac_ids):
            append_batch(fac_id, med_id, qtys[f_idx], 75 + ((idx * 7 + f_idx * 11) % 60))
            append_consumption(fac_id, med_id, burns[f_idx], trend=0.0, phase=(idx + f_idx) * 0.7)

    return batches, consumption


def build_initial_state() -> SimulationState:
    """Create the seeded healthcare supply network matching the Challenge Realistic Example plus regional clinics."""
    facilities = _build_facilities()
    routes = _build_routes()
    medicines = _build_medicines()
    med_by_id = {m.id: m for m in medicines}
    batches, consumption = _build_inventory_and_consumption(med_by_id, [f.id for f in facilities])

    audit_log = [
        AuditLogEntry(
            id="AUD-001",
            day=0,
            timestamp="Day 0 · 08:00",
            action_type="system_reset",
            actor="MedSupply AI Core",
            summary="Regional Supply Network Telemetry Synchronized",
            details="Ingested 24 essential medicine SKUs, batch expiry records, and 30-day historical consumption across 5 healthcare facilities.",
        )
    ]

    return SimulationState(
        current_day=0,
        scenario_name="Challenge Baseline (Regional 5-Facility Network)",
        facilities=facilities,
        routes=routes,
        medicines=medicines,
        batches=batches,
        consumption=consumption,
        transfers=[],
        purchase_orders=[],
        settings=EngineSettings(),
        audit_log=audit_log,
    )
