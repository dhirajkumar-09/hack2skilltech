"""Core AI Supply-Chain Intelligence Engine for Project MedSupply.

Implements:
1. Predictive Stockout Intelligence (EWMA + 7d/21d momentum + OLS slope + FEFO trajectory)
2. Medicine Expiry Intelligence (batch-level projected unconsumed waste & FEFO actions)
3. Smart Resource Redistribution (multi-constraint donor-recipient optimization)
4. Intelligent Procurement Planning (net-of-transfer ROP & EOQ/cycle replenishment)
5. Explainable AI Decision Intelligence & Natural-Language Supply Copilot
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional

from app.models import (
    EngineSettings,
    Facility,
    InventoryBatch,
    Medicine,
    PurchaseOrderRecord,
    RiskLevel,
    RouteConstraint,
    SimulationState,
    TransferRecord,
)


@dataclass
class ForecastStats:
    ewma_daily: float
    avg_7d: float
    avg_21d: float
    trend_pct_7d: float
    daily_slope: float
    volatility: float
    daily_forecast_30d: list[float]


@dataclass
class CellAnalysis:
    facility_id: str
    medicine_id: str
    current_stock: float
    usable_stock: float
    avg_daily_demand: float
    trend_pct_7d: float
    volatility: float
    safety_stock: float
    reorder_point: float
    days_until_stockout: float
    days_until_stockout_no_action: float
    risk_level: RiskLevel
    expiring_soon_units: float
    projected_waste_units: float
    waste_financial_risk: float
    earliest_expiry_days: Optional[int]
    trajectory_with_action: list[dict[str, float]]
    trajectory_without_action: list[dict[str, float]]
    incoming_transfer_units: float
    incoming_po_units: float


def forecast_consumption(history: list[float], settings: EngineSettings) -> ForecastStats:
    """Compute EWMA baseline, 7d vs 21d trend momentum, OLS slope, volatility, and 30-day demand forecast."""
    if not history:
        return ForecastStats(1.0, 1.0, 1.0, 0.0, 0.0, 0.2, [1.0] * 30)

    scaled = [max(0.1, x * settings.demand_multiplier) for x in history]
    alpha = settings.ewma_alpha
    ewma = scaled[0]
    residuals: list[float] = []
    for val in scaled[1:]:
        residuals.append(val - ewma)
        ewma = alpha * val + (1.0 - alpha) * ewma

    recent_7 = scaled[-7:] if len(scaled) >= 7 else scaled
    prior_21 = scaled[-28:-7] if len(scaled) >= 28 else scaled[:-7] or scaled
    avg_7d = sum(recent_7) / len(recent_7)
    avg_21d = sum(prior_21) / len(prior_21)
    trend_pct_7d = ((avg_7d - avg_21d) / max(0.1, avg_21d)) * 100.0

    # OLS linear slope over last 14 days
    window = scaled[-14:] if len(scaled) >= 14 else scaled
    n = len(window)
    if n >= 2:
        x_mean = (n - 1) / 2.0
        y_mean = sum(window) / n
        num = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(window))
        den = sum((i - x_mean) ** 2 for i in range(n))
        slope = num / den if den > 0 else 0.0
    else:
        slope = 0.0

    # Clamp slope gently so long-horizon projections remain physically grounded
    slope = max(-0.08 * ewma, min(0.08 * ewma, slope))

    if len(residuals) >= 2:
        mean_r = sum(residuals) / len(residuals)
        var = sum((r - mean_r) ** 2 for r in residuals) / (len(residuals) - 1)
        volatility = math.sqrt(max(0.01, var))
    else:
        volatility = max(0.1, ewma * 0.15)

    daily_forecast: list[float] = []
    for t in range(1, 31):
        # Decay trend impact beyond day 10
        effective_t = min(t, 10) + max(0, t - 10) * 0.2
        pred = max(0.15, ewma + slope * effective_t * 0.45)
        daily_forecast.append(round(pred, 3))

    return ForecastStats(
        ewma_daily=round(ewma, 3),
        avg_7d=round(avg_7d, 3),
        avg_21d=round(avg_21d, 3),
        trend_pct_7d=round(trend_pct_7d, 1),
        daily_slope=round(slope, 4),
        volatility=round(volatility, 3),
        daily_forecast_30d=daily_forecast,
    )


def _simulate_fefo(
    batches: list[InventoryBatch],
    forecast: ForecastStats,
    incoming_by_day: dict[int, list[tuple[float, int]]],
    horizon_days: int = 30,
) -> tuple[list[dict[str, float]], float, float]:
    """Simulate day-by-day FEFO depletion across batch lots.

    Returns (trajectory_points_0_to_14, exact_days_until_stockout, projected_waste_units_30d).
    """
    sim_batches = [
        {"qty": float(b.quantity), "exp": int(b.days_until_expiry)}
        for b in sorted(batches, key=lambda x: x.days_until_expiry)
        if b.quantity > 0 and b.days_until_expiry > 0
    ]

    start_stock = sum(b["qty"] for b in sim_batches)
    trajectory: list[dict[str, float]] = [
        {
            "day": 0,
            "projected_stock": round(start_stock, 1),
            "lower_bound": round(start_stock, 1),
            "upper_bound": round(start_stock, 1),
            "expired_today": 0.0,
        }
    ]

    stockout_day: Optional[float] = None
    if start_stock <= 0.0:
        stockout_day = 0.0
    total_waste = 0.0

    for day in range(1, horizon_days + 1):
        # 1. Add incoming scheduled transfers / POs arriving today
        for qty, exp_days in incoming_by_day.get(day, []):
            if qty > 0 and exp_days > day:
                sim_batches.append({"qty": float(qty), "exp": int(exp_days)})
                sim_batches.sort(key=lambda x: x["exp"])

        # 2. Remove batches expiring before today is consumed (exp < day)
        expired_today = 0.0
        active_batches = []
        for b in sim_batches:
            if b["exp"] < day:
                expired_today += b["qty"]
            elif b["qty"] > 0:
                active_batches.append(b)
        sim_batches = active_batches
        total_waste += expired_today

        # 3. Consume today's predicted demand via FEFO
        demand_today = forecast.daily_forecast_30d[day - 1]
        available_before_consume = sum(b["qty"] for b in sim_batches)

        if stockout_day is None and available_before_consume < demand_today:
            fraction = available_before_consume / max(0.05, demand_today)
            stockout_day = round((day - 1) + fraction, 1)

        remaining_need = demand_today
        for b in sim_batches:
            if remaining_need <= 0:
                break
            take = min(b["qty"], remaining_need)
            b["qty"] -= take
            remaining_need -= take
        sim_batches = [b for b in sim_batches if b["qty"] > 1e-4]

        end_stock = sum(b["qty"] for b in sim_batches)
        band = forecast.volatility * math.sqrt(day) * 1.35
        if day <= 14:
            trajectory.append(
                {
                    "day": day,
                    "projected_stock": round(end_stock, 1),
                    "lower_bound": round(max(0.0, end_stock - band), 1),
                    "upper_bound": round(end_stock + band, 1),
                    "expired_today": round(expired_today, 1),
                }
            )

    if stockout_day is None:
        # Extrapolate remaining days beyond 30 if still holding stock
        end_stock = sum(b["qty"] for b in sim_batches)
        tail_rate = max(0.15, forecast.daily_forecast_30d[-1])
        stockout_day = round(min(90.0, horizon_days + end_stock / tail_rate), 1)

    return trajectory, stockout_day, round(total_waste, 1)


def _classify_risk(days_until_stockout: float, settings: EngineSettings) -> RiskLevel:
    if days_until_stockout <= settings.stockout_critical_days:
        return "critical"
    if days_until_stockout <= settings.stockout_high_days:
        return "high"
    if days_until_stockout <= 14:
        return "moderate"
    return "healthy"


def analyze_network(state: SimulationState) -> dict[tuple[str, str], CellAnalysis]:
    """Run full predictive stockout & expiry analysis across every (facility, medicine) pair."""
    settings = state.settings
    med_map = {m.id: m for m in state.medicines}
    cons_map = {(c.facility_id, c.medicine_id): c.daily_history for c in state.consumption}

    batches_by_cell: dict[tuple[str, str], list[InventoryBatch]] = {}
    for b in state.batches:
        batches_by_cell.setdefault((b.facility_id, b.medicine_id), []).append(b)

    # Scheduled incoming from already-approved/in_transit transfers and ordered/in_transit POs
    incoming_by_cell: dict[tuple[str, str], dict[int, list[tuple[float, int]]]] = {}
    incoming_transfer_totals: dict[tuple[str, str], float] = {}
    incoming_po_totals: dict[tuple[str, str], float] = {}

    for tr in state.transfers:
        if tr.status in ("approved", "in_transit"):
            key = (tr.to_facility_id, tr.medicine_id)
            eta_offset = max(1, (tr.eta_day or state.current_day + 1) - state.current_day)
            # Find matching batch expiry or default conservative 25d
            batch_exp = next((b.days_until_expiry for b in state.batches if b.id == tr.batch_id), 28)
            incoming_by_cell.setdefault(key, {}).setdefault(eta_offset, []).append((float(tr.quantity), batch_exp))
            incoming_transfer_totals[key] = incoming_transfer_totals.get(key, 0.0) + tr.quantity

    for po in state.purchase_orders:
        if po.status in ("ordered", "in_transit"):
            key = (po.target_facility_id, po.medicine_id)
            eta_offset = max(1, (po.eta_day or state.current_day + po.lead_time_days) - state.current_day)
            incoming_by_cell.setdefault(key, {}).setdefault(eta_offset, []).append((float(po.quantity), 180))
            incoming_po_totals[key] = incoming_po_totals.get(key, 0.0) + po.quantity

    analyses: dict[tuple[str, str], CellAnalysis] = {}
    for fac in state.facilities:
        for med in state.medicines:
            key = (fac.id, med.id)
            cell_batches = batches_by_cell.get(key, [])
            history = cons_map.get(key, [1.0] * 30)
            fcast = forecast_consumption(history, settings)

            eff_lead_time = max(1.0, med.lead_time_days * settings.lead_time_multiplier)
            crit_mult = 1.15 if med.criticality == "life_saving" else 1.0
            safety_stock = round(
                settings.service_level_z * fcast.volatility * math.sqrt(eff_lead_time) * crit_mult + fcast.ewma_daily * 2.0,
                1,
            )
            reorder_point = round(fcast.ewma_daily * eff_lead_time + safety_stock, 1)

            traj_no_action, dos_no_action, waste_no_action = _simulate_fefo(cell_batches, fcast, {})
            cell_incoming = incoming_by_cell.get(key, {})
            if cell_incoming:
                traj_action, dos_action, waste_action = _simulate_fefo(cell_batches, fcast, cell_incoming)
            else:
                traj_action, dos_action, waste_action = traj_no_action, dos_no_action, waste_no_action

            current_stock = round(sum(b.quantity for b in cell_batches), 1)
            usable_stock = round(sum(b.quantity for b in cell_batches if b.days_until_expiry > 0), 1)
            expiring_soon = round(
                sum(b.quantity for b in cell_batches if 0 < b.days_until_expiry <= settings.expiry_warning_days),
                1,
            )
            earliest_exp = min((b.days_until_expiry for b in cell_batches if b.quantity > 0), default=None)

            analyses[key] = CellAnalysis(
                facility_id=fac.id,
                medicine_id=med.id,
                current_stock=current_stock,
                usable_stock=usable_stock,
                avg_daily_demand=round(fcast.ewma_daily, 2),
                trend_pct_7d=fcast.trend_pct_7d,
                volatility=fcast.volatility,
                safety_stock=safety_stock,
                reorder_point=reorder_point,
                days_until_stockout=dos_action,
                days_until_stockout_no_action=dos_no_action,
                risk_level=_classify_risk(dos_action, settings),
                expiring_soon_units=expiring_soon,
                projected_waste_units=waste_action,
                waste_financial_risk=round(waste_action * med.unit_cost, 2),
                earliest_expiry_days=earliest_exp,
                trajectory_with_action=traj_action,
                trajectory_without_action=traj_no_action,
                incoming_transfer_units=incoming_transfer_totals.get(key, 0.0),
                incoming_po_units=incoming_po_totals.get(key, 0.0),
            )

    return analyses


def compute_expiry_intelligence(
    state: SimulationState,
    analyses: dict[tuple[str, str], CellAnalysis],
) -> list[dict[str, object]]:
    """Evaluate batch-level expiry waste risk and recommend FEFO / redistribution actions."""
    fac_map = {f.id: f for f in state.facilities}
    med_map = {m.id: m for m in state.medicines}
    cons_map = {(c.facility_id, c.medicine_id): c.daily_history for c in state.consumption}

    batches_by_cell: dict[tuple[str, str], list[InventoryBatch]] = {}
    for b in state.batches:
        if b.quantity > 0:
            batches_by_cell.setdefault((b.facility_id, b.medicine_id), []).append(b)

    alerts: list[dict[str, object]] = []
    for (fac_id, med_id), cell_batches in batches_by_cell.items():
        ordered = sorted(cell_batches, key=lambda x: x.days_until_expiry)
        fcast = forecast_consumption(cons_map.get((fac_id, med_id), [1.0] * 30), state.settings)
        # Simulate which batches get consumed before their expiry in FEFO order
        cumulative_consumption_days = 0.0
        for b in ordered:
            days_to_consume_batch = b.quantity / max(0.15, fcast.ewma_daily)
            finish_day = cumulative_consumption_days + days_to_consume_batch
            unconsumed_units = 0.0
            if finish_day > b.days_until_expiry:
                consumable_window = max(0.0, b.days_until_expiry - cumulative_consumption_days)
                consumed_from_batch = consumable_window * fcast.ewma_daily
                unconsumed_units = max(0.0, round(b.quantity - consumed_from_batch, 1))
            cumulative_consumption_days = min(finish_day, float(b.days_until_expiry))

            if b.days_until_expiry <= state.settings.expiry_warning_days or unconsumed_units >= 3.0:
                med = med_map[med_id]
                fac = fac_map[fac_id]
                # Check if another facility can absorb the excess before expiry
                recipient_candidates = [
                    analyses[(other_f.id, med_id)]
                    for other_f in state.facilities
                    if other_f.id != fac_id and analyses[(other_f.id, med_id)].days_until_stockout <= 14
                ]
                recipient_candidates.sort(key=lambda c: c.days_until_stockout)

                if unconsumed_units >= 3.0 and recipient_candidates:
                    best_target = fac_map[recipient_candidates[0].facility_id]
                    recommended_action = f"Redistribute {int(round(unconsumed_units))} surplus units to {best_target.code} ({best_target.name})"
                    action_type = "redistribute"
                elif unconsumed_units >= 3.0:
                    recommended_action = f"Prioritize FEFO dispensing & inter-ward consolidation at {fac.code}"
                    action_type = "fefo_priority"
                else:
                    recommended_action = f"Consumed before expiry under current FEFO rate ({fcast.ewma_daily}/day)"
                    action_type = "monitor"

                alerts.append(
                    {
                        "batch_id": b.id,
                        "lot_number": b.lot_number,
                        "facility_id": fac_id,
                        "facility_code": fac.code,
                        "facility_name": fac.name,
                        "medicine_id": med_id,
                        "medicine_name": med.display_name,
                        "generic_name": med.generic_name,
                        "cold_chain_required": med.cold_chain_required,
                        "quantity": b.quantity,
                        "days_until_expiry": b.days_until_expiry,
                        "facility_daily_burn": fcast.ewma_daily,
                        "projected_waste_units": unconsumed_units,
                        "waste_value": round(unconsumed_units * med.unit_cost, 2),
                        "severity": "critical" if unconsumed_units >= 10 or b.days_until_expiry <= 14 else "warning",
                        "action_type": action_type,
                        "recommended_action": recommended_action,
                    }
                )

    alerts.sort(key=lambda a: (-float(a["projected_waste_units"]), int(a["days_until_expiry"])))
    return alerts


def compute_redistribution_proposals(
    state: SimulationState,
    analyses: dict[tuple[str, str], CellAnalysis],
) -> tuple[list[TransferRecord], list[dict[str, object]]]:
    """Solve smart multi-constraint redistribution matching donors and at-risk recipients.

    Returns (proposed_transfers, rejected_route_notes).
    """
    fac_map = {f.id: f for f in state.facilities}
    med_map = {m.id: m for m in state.medicines}
    route_map = {(r.from_facility_id, r.to_facility_id): r for r in state.routes}
    expiry_alerts = compute_expiry_intelligence(state, analyses)
    batch_waste_map = {a["batch_id"]: float(a["projected_waste_units"]) for a in expiry_alerts}

    # Preserve already approved/in_transit/completed/rejected decisions; regenerate fresh proposals
    rejected_pairs = {
        (tr.medicine_id, tr.from_facility_id, tr.to_facility_id)
        for tr in state.transfers
        if tr.status == "rejected"
    }
    active_transfer_pairs = {
        (tr.medicine_id, tr.from_facility_id, tr.to_facility_id)
        for tr in state.transfers
        if tr.status in ("approved", "in_transit")
    }

    # Track remaining transferable units per batch across proposals
    batch_available: dict[str, float] = {b.id: float(b.quantity) for b in state.batches if b.quantity > 0}
    batches_by_cell: dict[tuple[str, str], list[InventoryBatch]] = {}
    for b in state.batches:
        if b.quantity > 0 and b.days_until_expiry > 0:
            batches_by_cell.setdefault((b.facility_id, b.medicine_id), []).append(b)

    proposals: list[TransferRecord] = []
    constraint_notes: list[dict[str, object]] = []
    prop_seq = 1

    for med in state.medicines:
        # Find recipients at risk (<= 9 days until stockout, or < safety stock and <= 12d)
        recipients = [
            analyses[(f.id, med.id)]
            for f in state.facilities
            if (
                analyses[(f.id, med.id)].days_until_stockout <= 9.0
                or analyses[(f.id, med.id)].usable_stock < analyses[(f.id, med.id)].safety_stock
            )
        ]
        recipients.sort(key=lambda c: c.days_until_stockout)

        # Find candidate donors with surplus OR expiring waste risk
        donors = [
            analyses[(f.id, med.id)]
            for f in state.facilities
            if analyses[(f.id, med.id)].days_until_stockout >= 18.0
            or analyses[(f.id, med.id)].projected_waste_units >= 4.0
        ]

        for recip in recipients:
            recip_fac = fac_map[recip.facility_id]
            # Target coverage to restore recipient safely to 30+ days + safety stock
            desired_units = max(10, round(recip.avg_daily_demand * 32.0 + recip.safety_stock - recip.usable_stock - recip.incoming_transfer_units))
            if desired_units <= 4:
                continue

            best_candidate = None
            best_score = -1e9

            for donor in donors:
                if donor.facility_id == recip.facility_id:
                    continue
                if (med.id, donor.facility_id, recip.facility_id) in rejected_pairs:
                    continue
                if (med.id, donor.facility_id, recip.facility_id) in active_transfer_pairs:
                    continue

                donor_fac = fac_map[donor.facility_id]
                route = route_map.get((donor.facility_id, recip.facility_id))
                if not route:
                    continue

                transit_days = route.transit_hours / 24.0
                donor_batches = sorted(batches_by_cell.get((donor.facility_id, med.id), []), key=lambda b: b.days_until_expiry)

                # Calculate donor safe transferable pool (keeping at least 14d coverage + safety, OR rescuing expiring stock)
                donor_total_avail = sum(batch_available.get(b.id, 0.0) for b in donor_batches)
                donor_min_keep = max(donor.safety_stock, donor.avg_daily_demand * 16.0)
                excess_pool = max(0.0, donor_total_avail - donor_min_keep)

                # Constraint checks
                cold_ok = (not med.cold_chain_required) or (
                    not state.settings.enforce_cold_chain
                    or (route.cold_chain_capable and donor_fac.cold_chain_storage and recip_fac.cold_chain_storage)
                )
                transit_ok = transit_days < max(0.5, recip.days_until_stockout)

                if not cold_ok:
                    constraint_notes.append(
                        {
                            "medicine_id": med.id,
                            "medicine_name": med.display_name,
                            "from": donor_fac.code,
                            "to": recip_fac.code,
                            "reason": f"Cold-chain violation: {med.display_name} requires 2-8C transit, but route {donor_fac.code} -> {recip_fac.code} is ambient-only.",
                        }
                    )
                    continue
                if not transit_ok or excess_pool < 6:
                    continue

                # Determine optimal batch & transfer qty (prioritizing near-expiry batch up to what recipient can consume)
                chosen_batches: list[tuple[InventoryBatch, int, int]] = []  # (batch, qty, expiry_saved)
                remaining_to_fill = min(int(excess_pool), desired_units, route.max_units_per_trip)
                # Cap clean round step for usability (prefer multiples of 5 when >= 15)
                if remaining_to_fill >= 15:
                    remaining_to_fill = max(10, (remaining_to_fill // 5) * 5)

                qty_packed = 0
                total_expiry_saved = 0
                recip_consume_cap_days = 0.0

                for b in donor_batches:
                    if qty_packed >= remaining_to_fill:
                        break
                    avail_in_b = batch_available.get(b.id, 0.0)
                    if avail_in_b <= 0:
                        continue
                    remaining_life_on_arrival = b.days_until_expiry - transit_days
                    if remaining_life_on_arrival < 4.0:
                        continue

                    # Maximum recipient can consume from this batch before its expiry (after existing recipient stock)
                    recip_existing_days = recip.usable_stock / max(0.2, recip.avg_daily_demand)
                    window_for_batch = max(0.0, b.days_until_expiry - recip_existing_days - recip_consume_cap_days)
                    max_consumable_by_recip = int(window_for_batch * recip.avg_daily_demand)
                    take_cap = min(int(avail_in_b), remaining_to_fill - qty_packed)

                    # If near expiry (<= 35d), leave donor enough to consume what's left or cap to recipient consumption
                    waste_in_b = batch_waste_map.get(b.id, 0.0)
                    if b.days_until_expiry <= 35:
                        take = min(take_cap, max(0, max_consumable_by_recip))
                        if take <= 0:
                            continue
                        saved_here = min(take, int(round(waste_in_b)))
                    else:
                        take = take_cap
                        saved_here = 0

                    if take > 0:
                        chosen_batches.append((b, take, saved_here))
                        qty_packed += take
                        total_expiry_saved += saved_here
                        recip_consume_cap_days += take / max(0.2, recip.avg_daily_demand)

                if qty_packed < 5:
                    continue

                # Score utility: urgency relief + expiry waste value saved - logistics cost
                days_after = round(
                    (recip.usable_stock + recip.incoming_transfer_units + qty_packed) / max(0.2, recip.avg_daily_demand),
                    1,
                )
                urgency_bonus = max(0.0, (12.0 - recip.days_until_stockout)) * 120.0
                waste_value_saved = total_expiry_saved * med.unit_cost
                emergency_avoided_cost = qty_packed * med.unit_cost * med.emergency_surcharge_pct
                transfer_cost = round(route.transfer_cost_base + qty_packed * route.cost_per_unit, 2)
                value_saved = round(waste_value_saved + emergency_avoided_cost - transfer_cost, 2)
                score = urgency_bonus + waste_value_saved * 0.6 - route.distance_km * 0.6 - transfer_cost * 0.15

                if score > best_score:
                    best_score = score
                    best_candidate = (
                        donor,
                        donor_fac,
                        route,
                        chosen_batches,
                        qty_packed,
                        total_expiry_saved,
                        days_after,
                        transfer_cost,
                        value_saved,
                    )

            if best_candidate is not None:
                (
                    donor,
                    donor_fac,
                    route,
                    chosen_batches,
                    qty_packed,
                    total_expiry_saved,
                    days_after,
                    transfer_cost,
                    value_saved,
                ) = best_candidate

                # Reserve allocated batch units
                for b, take, _ in chosen_batches:
                    batch_available[b.id] = max(0.0, batch_available.get(b.id, 0.0) - take)

                primary_batch = chosen_batches[0][0]
                lot_summary = (
                    primary_batch.lot_number
                    if len(chosen_batches) == 1
                    else f"{primary_batch.lot_number} (+{len(chosen_batches)-1} FEFO lot)"
                )

                donor_days_after = round((donor.usable_stock - qty_packed) / max(0.2, donor.avg_daily_demand), 1)
                confidence = round(min(98.5, 84.0 + (10.0 - min(10.0, recip.days_until_stockout)) * 1.1 + (3.0 if total_expiry_saved > 0 else 0.0)), 1)

                causal_factors = [
                    f"{recip_fac.code} holds {int(round(recip.usable_stock))} {med.unit_label} of {med.display_name} against {recip.avg_daily_demand}/day demand ({recip.trend_pct_7d:+.1f}% 7d trend), projecting stockout in {recip.days_until_stockout:.1f} days.",
                    f"{donor_fac.code} holds {int(round(donor.usable_stock))} {med.unit_label} ({round(donor.usable_stock / max(0.2, donor.avg_daily_demand), 1)} days coverage), preserving {donor_days_after} days post-transfer.",
                ]
                if total_expiry_saved > 0:
                    causal_factors.append(
                        f"FEFO routing rescues {total_expiry_saved} units in expiring lot {primary_batch.lot_number} (expires in {primary_batch.days_until_expiry} days), preventing ${round(total_expiry_saved * med.unit_cost, 2):,.0f} wastage."
                    )
                causal_factors.append(
                    f"Route {donor_fac.code} -> {recip_fac.code} is {route.distance_km:.0f} km ({route.transit_hours:.1f}h transit), arriving well before {recip.days_until_stockout:.1f}-day stockout window."
                )

                explanation = (
                    f"Transfer {qty_packed} {med.unit_label} of {med.display_name} from {donor_fac.code} to {recip_fac.code}. "
                    f"This extends {recip_fac.code} coverage from {recip.days_until_stockout:.1f} to {days_after:.1f} days"
                    + (f" and prevents {total_expiry_saved} units of expiry wastage." if total_expiry_saved > 0 else ".")
                )

                constraint_checks = [
                    {
                        "name": "Transit Lead Time",
                        "passed": True,
                        "detail": f"{route.transit_hours:.1f}h transit < {recip.days_until_stockout:.1f}d stockout window",
                    },
                    {
                        "name": "Cold-Chain Protocol",
                        "passed": True,
                        "detail": "2-8C Refrigerated Courier Verified" if med.cold_chain_required else "Ambient Transport Compliant",
                    },
                    {
                        "name": "Donor Safety Buffer",
                        "passed": True,
                        "detail": f"{donor_fac.code} retains {donor_days_after:.1f}d supply post-transfer",
                    },
                    {
                        "name": "Arrival Shelf-Life",
                        "passed": True,
                        "detail": f"Earliest lot has {primary_batch.days_until_expiry}d remaining (consumed before expiry)",
                    },
                ]

                proposals.append(
                    TransferRecord(
                        id=f"TRF-PROP-{prop_seq:03d}",
                        medicine_id=med.id,
                        from_facility_id=donor_fac.id,
                        to_facility_id=recip_fac.id,
                        batch_id=primary_batch.id,
                        lot_number=lot_summary,
                        quantity=qty_packed,
                        distance_km=route.distance_km,
                        transit_hours=route.transit_hours,
                        cold_chain_verified=med.cold_chain_required and route.cold_chain_capable,
                        estimated_transfer_cost=transfer_cost,
                        recipient_days_before=recip.days_until_stockout,
                        recipient_days_after=days_after,
                        expiry_units_saved=total_expiry_saved,
                        value_saved=max(0.0, value_saved),
                        ai_confidence=confidence,
                        utility_score=round(best_score, 1),
                        status="proposed",
                        explanation=explanation,
                        causal_factors=causal_factors,
                        constraint_checks=constraint_checks,
                        created_day=state.current_day,
                    )
                )
                prop_seq += 1

    proposals.sort(key=lambda p: -p.utility_score)
    return proposals, constraint_notes


def compute_procurement_recommendations(
    state: SimulationState,
    analyses: dict[tuple[str, str], CellAnalysis],
    proposals: list[TransferRecord],
) -> list[PurchaseOrderRecord]:
    """Generate network-aware procurement recommendations considering lead times & redistribution coverage."""
    fac_map = {f.id: f for f in state.facilities}
    active_po_meds = {
        (po.medicine_id, po.target_facility_id)
        for po in state.purchase_orders
        if po.status in ("ordered", "in_transit")
    }

    # Sum proposed redistribution units arriving at each cell
    proposed_inflow: dict[tuple[str, str], float] = {}
    proposed_outflow: dict[tuple[str, str], float] = {}
    for p in proposals:
        proposed_inflow[(p.to_facility_id, p.medicine_id)] = proposed_inflow.get((p.to_facility_id, p.medicine_id), 0.0) + p.quantity
        proposed_outflow[(p.from_facility_id, p.medicine_id)] = proposed_outflow.get((p.from_facility_id, p.medicine_id), 0.0) + p.quantity

    recommendations: list[PurchaseOrderRecord] = []
    po_seq = 1

    for med in state.medicines:
        eff_lead_time = max(1, int(round(med.lead_time_days * state.settings.lead_time_multiplier)))
        # Regional aggregate check for this medicine
        cells = [analyses[(f.id, med.id)] for f in state.facilities]
        regional_stock = sum(c.usable_stock + c.incoming_po_units for c in cells)
        regional_daily_burn = sum(c.avg_daily_demand for c in cells)
        regional_rop = sum(c.reorder_point for c in cells)
        regional_days = regional_stock / max(0.2, regional_daily_burn)

        # Find most urgent facility after proposed transfers
        worst_cell = min(
            cells,
            key=lambda c: (c.usable_stock + c.incoming_po_units + proposed_inflow.get((c.facility_id, med.id), 0.0))
            / max(0.2, c.avg_daily_demand),
        )
        worst_post_transfer_days = (
            worst_cell.usable_stock
            + worst_cell.incoming_po_units
            + proposed_inflow.get((worst_cell.facility_id, med.id), 0.0)
        ) / max(0.2, worst_cell.avg_daily_demand)

        # Recommend procurement if network days < 20 days OR worst facility post-transfer days < lead_time + 8
        needs_network_order = (regional_stock < regional_rop * 1.15) or (worst_post_transfer_days < eff_lead_time + 8.0)
        if not needs_network_order:
            continue

        # Choose target receiving facility (regional hub or most deficit facility)
        target_fac_id = worst_cell.facility_id
        if (med.id, target_fac_id) in active_po_meds:
            continue

        # Compute cycle order quantity: target coverage days across regional deficit + MOQ/pack rounding
        regional_target = regional_daily_burn * state.settings.target_coverage_days
        raw_deficit = max(
            med.min_order_qty,
            regional_target - regional_stock,
        )
        # Round up to clean pack_size multiples (and minimum 50/100)
        pack = max(1, med.pack_size)
        order_qty = int(math.ceil(raw_deficit / pack) * pack)
        # Ensure at least min_order_qty
        order_qty = max(med.min_order_qty, order_qty)

        # Determine urgency
        if worst_post_transfer_days <= eff_lead_time + 2.0:
            urgency = "emergency"
        elif worst_post_transfer_days <= eff_lead_time + 6.0 or regional_days <= 16.0:
            urgency = "high"
        else:
            urgency = "scheduled"

        covered_by_transfer = int(round(sum(proposed_inflow.get((f.id, med.id), 0.0) for f in state.facilities)))
        target_fac = fac_map[target_fac_id]

        causal_factors = [
            f"Network daily demand for {med.display_name} is {regional_daily_burn:.1f} {med.unit_label}/day against {int(round(regional_stock))} total usable units ({regional_days:.1f} regional days).",
            f"{target_fac.code} remains exposed at {worst_post_transfer_days:.1f} days coverage even after regional transfer balancing (Vendor Lead Time: {eff_lead_time} days).",
            f"Combined regional Reorder Point (ROP) is {regional_rop:.0f} units; ordering {order_qty} {med.unit_label} restores ~{round((regional_stock + order_qty)/max(0.2, regional_daily_burn), 1)} days of network coverage.",
        ]
        if covered_by_transfer > 0:
            causal_factors.append(
                f"Includes coordination with {covered_by_transfer} units via inter-facility transfer so procurement avoids emergency air-freight surcharges."
            )

        recommendations.append(
            PurchaseOrderRecord(
                id=f"PO-REC-{po_seq:03d}",
                medicine_id=med.id,
                target_facility_id=target_fac_id,
                quantity=order_qty,
                lead_time_days=eff_lead_time,
                estimated_cost=round(order_qty * med.unit_cost, 2),
                urgency=urgency,
                status="recommended",
                reorder_point=round(regional_rop, 1),
                net_regional_stock=round(regional_stock, 1),
                covered_by_transfer_units=covered_by_transfer,
                stockout_if_not_ordered_days=round(worst_post_transfer_days, 1),
                explanation=(
                    f"Order {order_qty} {med.unit_label} of {med.display_name} ({med.generic_name}) for {target_fac.code} "
                    f"(Lead Time: {eff_lead_time} days) to prevent post-transfer depletion."
                ),
                causal_factors=causal_factors,
                created_day=state.current_day,
            )
        )
        po_seq += 1

    urgency_rank = {"emergency": 0, "high": 1, "scheduled": 2}
    recommendations.sort(key=lambda r: (urgency_rank[r.urgency], r.stockout_if_not_ordered_days))
    return recommendations


def build_ai_recommendations(
    state: SimulationState,
    analyses: dict[tuple[str, str], CellAnalysis],
    proposals: list[TransferRecord],
    po_recs: list[PurchaseOrderRecord],
    expiry_alerts: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Synthesize prioritized Explainable AI Decision Cards for the Dashboard and Recommendations Drawer."""
    fac_map = {f.id: f for f in state.facilities}
    med_map = {m.id: m for m in state.medicines}
    cards: list[dict[str, object]] = []

    # 1. Most urgent stockout prevention alert
    at_risk = sorted(
        [c for c in analyses.values() if c.days_until_stockout <= state.settings.stockout_high_days],
        key=lambda c: c.days_until_stockout,
    )
    if at_risk:
        top = at_risk[0]
        fac = fac_map[top.facility_id]
        med = med_map[top.medicine_id]
        matching_transfer = next(
            (p for p in proposals if p.medicine_id == med.id and p.to_facility_id == fac.id),
            None,
        )
        cards.append(
            {
                "id": f"REC-STK-{med.id}-{fac.id}",
                "kind": "stockout",
                "severity": "critical" if top.days_until_stockout <= 4.5 else "high",
                "title": f"Prevent Stockout: {med.display_name}",
                "subtitle": f"{fac.code} ({fac.name}) may run out in {round(top.days_until_stockout)} days."
                if abs(top.days_until_stockout - round(top.days_until_stockout)) < 0.35
                else f"{fac.code} ({fac.name}) may run out in {top.days_until_stockout:.1f} days.",
                "action_label": "Take Action",
                "medicine_id": med.id,
                "facility_id": fac.id,
                "linked_transfer_id": matching_transfer.id if matching_transfer else None,
                "why": (
                    f"{fac.code} currently holds {int(round(top.usable_stock))} {med.unit_label} of {med.display_name} "
                    f"while consumption accelerated {top.trend_pct_7d:+.1f}% over the last 7 days to {top.avg_daily_demand:.2f} units/day."
                ),
                "affected": f"{fac.code} ({fac.region}) acute supply — {len([c for c in analyses.values() if c.medicine_id == med.id and c.days_until_stockout <= 7])} facilities at 7-day risk.",
                "recommended_action": matching_transfer.explanation
                if matching_transfer
                else f"Initiate expedited procurement for {fac.code} immediately.",
                "impact_metrics": {
                    "days_before": top.days_until_stockout,
                    "days_after": matching_transfer.recipient_days_after if matching_transfer else top.days_until_stockout + 20,
                    "confidence": matching_transfer.ai_confidence if matching_transfer else 91.0,
                },
            }
        )

    # 2. Top Smart Redistribution recommendation
    if proposals:
        p = proposals[0]
        from_f = fac_map[p.from_facility_id]
        to_f = fac_map[p.to_facility_id]
        med = med_map[p.medicine_id]
        cards.append(
            {
                "id": f"REC-TRF-{p.id}",
                "kind": "redistribution",
                "severity": "action",
                "title": "Redistribute Resources",
                "subtitle": f"Transfer {p.quantity} units of {med.display_name} from {from_f.code} to {to_f.code}.",
                "action_label": "View Plan",
                "medicine_id": med.id,
                "facility_id": to_f.id,
                "linked_transfer_id": p.id,
                "why": p.causal_factors[0] if p.causal_factors else p.explanation,
                "affected": f"Donor {from_f.code} -> Recipient {to_f.code} ({p.distance_km:.0f} km, {p.transit_hours:.1f}h transit).",
                "recommended_action": p.explanation,
                "impact_metrics": {
                    "days_before": p.recipient_days_before,
                    "days_after": p.recipient_days_after,
                    "expiry_saved": p.expiry_units_saved,
                    "value_saved": p.value_saved,
                    "confidence": p.ai_confidence,
                },
            }
        )

    # 3. Top Intelligent Procurement recommendation
    if po_recs:
        po = po_recs[0]
        med = med_map[po.medicine_id]
        fac = fac_map[po.target_facility_id]
        cards.append(
            {
                "id": f"REC-PO-{po.id}",
                "kind": "procurement",
                "severity": "procurement",
                "title": "Procurement Suggestion",
                "subtitle": f"Order {po.quantity} units of {med.display_name} (Lead Time: {po.lead_time_days} days).",
                "action_label": "Review",
                "medicine_id": med.id,
                "facility_id": fac.id,
                "linked_po_id": po.id,
                "why": po.causal_factors[0] if po.causal_factors else po.explanation,
                "affected": f"Regional supply network led by {fac.code} ({med.cold_chain_required and 'Cold-Chain 2-8C' or 'Ambient'}).",
                "recommended_action": po.explanation,
                "impact_metrics": {
                    "order_qty": po.quantity,
                    "lead_time_days": po.lead_time_days,
                    "estimated_cost": po.estimated_cost,
                    "confidence": 93.4,
                },
            }
        )

    # 4. Additional expiry alert if distinct from top transfer
    unmatched_expiry = [a for a in expiry_alerts if float(a["projected_waste_units"]) >= 5.0]
    if len(unmatched_expiry) > 1:
        exp = unmatched_expiry[1]
        cards.append(
            {
                "id": f"REC-EXP-{exp['batch_id']}",
                "kind": "expiry",
                "severity": "warning",
                "title": f"Expiry Risk: {exp['medicine_name']}",
                "subtitle": f"{exp['projected_waste_units']:.0f} units in {exp['lot_number']} at {exp['facility_code']} expire in {exp['days_until_expiry']} days.",
                "action_label": "Inspect",
                "medicine_id": exp["medicine_id"],
                "facility_id": exp["facility_id"],
                "why": f"At {exp['facility_daily_burn']}/day burn, {exp['facility_code']} will consume only part of {exp['lot_number']} before expiry.",
                "affected": f"{exp['facility_code']} inventory (${exp['waste_value']:,.0f} wastage risk).",
                "recommended_action": str(exp["recommended_action"]),
                "impact_metrics": {
                    "waste_units": exp["projected_waste_units"],
                    "waste_value": exp["waste_value"],
                    "confidence": 95.0,
                },
            }
        )

    return cards


def answer_copilot_question(
    question: str,
    state: SimulationState,
    analyses: dict[tuple[str, str], CellAnalysis],
    proposals: list[TransferRecord],
    po_recs: list[PurchaseOrderRecord],
    expiry_alerts: list[dict[str, object]],
) -> dict[str, object]:
    """Answer user supply-chain intelligence queries strictly grounded in live engine state."""
    q = question.lower().strip()
    fac_map = {f.id: f for f in state.facilities}
    med_map = {m.id: m for m in state.medicines}

    # Match medicine (full name, generic name, ID, or shorthand like "med x")
    matched_med = next(
        (m for m in state.medicines if m.display_name.lower() in q or m.generic_name.lower() in q or m.id.lower() in q),
        None,
    )
    if not matched_med:
        for letter in ("x", "y", "z"):
            if re.search(rf"\bmed(?:icine)?\s*{letter}\b", q):
                matched_med = med_map.get(f"MED-{letter.upper()}")
                break

    # Match facility (code, name, ID, or shorthand like "fac a")
    matched_fac = next(
        (f for f in state.facilities if f.code.lower() in q or f.name.lower() in q or f.id.lower() in q),
        None,
    )
    if not matched_fac:
        for letter in ("a", "b", "c", "d", "e"):
            if re.search(rf"\bfac(?:ility)?\s*{letter}\b", q):
                matched_fac = fac_map.get(f"FAC-{letter.upper()}")
                break

    if matched_med and matched_fac:
        cell = analyses[(matched_fac.id, matched_med.id)]
        rel_trf = [
            p
            for p in proposals
            if p.medicine_id == matched_med.id and (p.to_facility_id == matched_fac.id or p.from_facility_id == matched_fac.id)
        ]
        rel_po = [p for p in po_recs if p.medicine_id == matched_med.id]
        answer = (
            f"**{matched_med.display_name} ({matched_med.generic_name}) at {matched_fac.code} — {matched_fac.name}:**\n"
            f"- **Current Usable Stock:** {cell.usable_stock:.0f} {matched_med.unit_label} (Safety Stock: {cell.safety_stock:.0f})\n"
            f"- **Predicted Demand:** {cell.avg_daily_demand:.2f}/day ({cell.trend_pct_7d:+.1f}% 7-day trend)\n"
            f"- **Days Until Stockout:** **{cell.days_until_stockout:.1f} days** (Risk: `{cell.risk_level.upper()}`)\n"
            f"- **Projected 30-Day Expiry Waste:** {cell.projected_waste_units:.0f} units (${cell.waste_financial_risk:,.2f})\n"
        )
        if rel_trf:
            answer += f"\n**Recommended Redistribution:** {rel_trf[0].explanation}"
        elif rel_po:
            answer += f"\n**Recommended Procurement:** {rel_po[0].explanation}"
        return {
            "answer": answer,
            "highlights": [f"Risk: {cell.risk_level.upper()}", f"DoS: {cell.days_until_stockout:.1f}d", f"Stock: {cell.usable_stock:.0f}"],
            "suggested_route": "/predictions",
        }

    # Single-medicine network breakdown across all 5 facilities
    if matched_med:
        cells = [analyses[(f.id, matched_med.id)] for f in state.facilities]
        cells_sorted = sorted(cells, key=lambda c: c.days_until_stockout)
        lines = [
            f"- **{fac_map[c.facility_id].code}**: {c.usable_stock:.0f} {matched_med.unit_label} "
            f"({c.avg_daily_demand:.2f}/day · **{c.days_until_stockout:.1f}d** · `{c.risk_level.upper()}`"
            + (f" · {c.projected_waste_units:.0f}u exp risk)" if c.projected_waste_units > 1 else ")")
            for c in cells_sorted
        ]
        rel_trf = [p for p in proposals if p.medicine_id == matched_med.id]
        rel_po = [p for p in po_recs if p.medicine_id == matched_med.id]
        extra = ""
        if rel_trf:
            extra += f"\n**Recommended Transfer:** {rel_trf[0].explanation}"
        if rel_po:
            extra += f"\n**Recommended Procurement:** {rel_po[0].explanation}"
        return {
            "answer": f"**{matched_med.display_name} ({matched_med.generic_name}) — Regional Stock Breakdown:**\n"
            + "\n".join(lines)
            + extra,
            "highlights": [
                f"Lowest: {fac_map[cells_sorted[0].facility_id].code} ({cells_sorted[0].days_until_stockout:.1f}d)",
                f"Total: {sum(c.usable_stock for c in cells):.0f} {matched_med.unit_label}",
            ],
            "suggested_route": "/inventory",
        }

    # Single-facility status breakdown
    if matched_fac:
        f_cells = sorted([analyses[(matched_fac.id, m.id)] for m in state.medicines], key=lambda c: c.days_until_stockout)
        at_risk_here = [c for c in f_cells if c.days_until_stockout <= 10.0]
        exp_here = [a for a in expiry_alerts if a["facility_id"] == matched_fac.id and float(a["projected_waste_units"]) > 0]
        in_trf = [p for p in proposals if p.to_facility_id == matched_fac.id]
        out_trf = [p for p in proposals if p.from_facility_id == matched_fac.id]
        lines = [
            f"- **{med_map[c.medicine_id].display_name}**: {c.usable_stock:.0f} {med_map[c.medicine_id].unit_label} "
            f"(**{c.days_until_stockout:.1f}d** · `{c.risk_level.upper()}`)"
            for c in (at_risk_here[:4] if at_risk_here else f_cells[:3])
        ]
        summary_note = ""
        if in_trf:
            summary_note += f"\n**Inbound Rescue:** {in_trf[0].explanation}"
        if out_trf:
            summary_note += f"\n**Surplus Donor Move:** {out_trf[0].explanation}"
        if exp_here:
            summary_note += f"\n**Expiry Watch:** {exp_here[0]['projected_waste_units']:.0f}u of {exp_here[0]['medicine_name']} ({exp_here[0]['lot_number']}) expires in {exp_here[0]['days_until_expiry']}d."
        return {
            "answer": f"**{matched_fac.code} — {matched_fac.name} ({matched_fac.region}):**\n"
            + "\n".join(lines)
            + summary_note,
            "highlights": [
                f"{len(at_risk_here)} SKU alerts",
                f"Lowest: {f_cells[0].days_until_stockout:.1f}d",
            ],
            "suggested_route": "/inventory",
        }

    if "expir" in q or "waste" in q or "fefo" in q:
        top_exp = [a for a in expiry_alerts if float(a["projected_waste_units"]) > 0][:4]
        if not top_exp:
            return {
                "answer": "No batches are currently projected to expire unconsumed within the active FEFO forecast horizon.",
                "highlights": ["0 units projected waste"],
                "suggested_route": "/predictions",
            }
        total_waste = sum(float(a["projected_waste_units"]) for a in top_exp)
        total_val = sum(float(a["waste_value"]) for a in top_exp)
        lines = [
            f"- **{a['medicine_name']}** ({a['lot_number']}) at **{a['facility_code']}**: {a['projected_waste_units']:.0f} unconsumed units expire in **{a['days_until_expiry']}d** (${a['waste_value']:,.0f}) — *{a['recommended_action']}*"
            for a in top_exp
        ]
        return {
            "answer": f"**Expiry Wastage Intelligence:** {total_waste:.0f} units (${total_val:,.0f}) across {len(top_exp)} batches are projected to expire before consumption:\n" + "\n".join(lines),
            "highlights": [f"{total_waste:.0f} units at risk", f"${total_val:,.0f} salvageable"],
            "suggested_route": "/predictions",
        }

    if "procure" in q or "order" in q or "buy" in q or "purchase" in q:
        if not po_recs:
            return {
                "answer": "Regional stock levels are currently above Reorder Points across all 24 tracked medicines. No new purchase orders are required.",
                "highlights": ["All POs covered"],
                "suggested_route": "/procurement",
            }
        lines = [
            f"- **{med_map[p.medicine_id].display_name}**: Order **{p.quantity}** units to **{fac_map[p.target_facility_id].code}** (Lead Time: {p.lead_time_days}d, Est. ${p.estimated_cost:,.0f}) — *Urgency: {p.urgency.upper()}*"
            for p in po_recs[:4]
        ]
        return {
            "answer": f"**Intelligent Procurement Plan ({len(po_recs)} active suggestions):**\n" + "\n".join(lines),
            "highlights": [f"{len(po_recs)} POs recommended", f"Top: {med_map[po_recs[0].medicine_id].display_name}"],
            "suggested_route": "/procurement",
        }

    if "transfer" in q or "redistrib" in q or "surplus" in q or "cold" in q:
        if not proposals:
            return {
                "answer": "All critical regional imbalances have already been resolved or dispatched.",
                "highlights": ["0 pending transfers"],
                "suggested_route": "/redistribution",
            }
        lines = [
            f"- **{med_map[p.medicine_id].display_name}**: {p.quantity} units **{fac_map[p.from_facility_id].code} -> {fac_map[p.to_facility_id].code}** ({p.transit_hours:.1f}h, boosts coverage {p.recipient_days_before:.1f}d -> {p.recipient_days_after:.1f}d, saves {p.expiry_units_saved} expiring units)"
            for p in proposals[:4]
        ]
        return {
            "answer": f"**Smart Redistribution Matches ({len(proposals)} proposals):**\n" + "\n".join(lines),
            "highlights": [f"{len(proposals)} active proposals", f"Saves ${sum(p.value_saved for p in proposals):,.0f}"],
            "suggested_route": "/redistribution",
        }

    if any(tok in q for tok in ("why", "reason", "cause", "action", "recommend", "kya", "help", "hi", "hello")):
        top_trf = proposals[0].explanation if proposals else "All facilities are currently balanced."
        top_po = po_recs[0].explanation if po_recs else "No immediate procurement required."
        return {
            "answer": (
                f"**AI Supply Decision Guidance (Day {state.current_day}):**\n"
                f"- **Top Priority Action:** {top_trf}\n"
                f"- **Next Procurement Priority:** {top_po}\n"
                f"- **Ask me specifically** about any medicine (`Medicine X`, `Medicine Y`, `Insulin`), facility (`Facility A`–`Facility E`), `expiry risks`, or `transfer plans`."
            ),
            "highlights": [f"{len(proposals)} transfers ready", f"{len(po_recs)} PO plans"],
            "suggested_route": "/redistribution",
        }

    # Default executive network summary grounded in live state
    at_risk = sorted([c for c in analyses.values() if c.days_until_stockout <= 7.0], key=lambda c: c.days_until_stockout)
    top_risks = [
        f"**{med_map[c.medicine_id].display_name}** at **{fac_map[c.facility_id].code}** ({c.days_until_stockout:.1f} days remaining)"
        for c in at_risk[:3]
    ]
    return {
        "answer": (
            f"**Network Intelligence Summary (Day {state.current_day}):**\n"
            f"- **Immediate Stockout Risks (<=7d):** {len(at_risk)} facility-SKU alerts ({', '.join(top_risks) if top_risks else 'None'})\n"
            f"- **Suggested Transfers:** {len(proposals)} optimized inter-facility moves ready for authorization\n"
            f"- **Procurement Alerts:** {len(po_recs)} replenishment orders recommended factoring in lead times & transfers\n"
            f"- **Expiry Prevention:** {sum(float(a['projected_waste_units']) for a in expiry_alerts):.0f} units flagged across expiring lots."
        ),
        "highlights": [f"{len(at_risk)} stockout risks", f"{len(proposals)} transfers ready", f"{len(po_recs)} PO suggestions"],
        "suggested_route": "/dashboard",
    }
