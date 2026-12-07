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


def _generate_history(base_daily: float, trend_per_day: float = 0.0, amplitude: float = 0.12, phase: float = 0.0) -> list[float]:
    """Generate 30-day deterministic daily consumption series (oldest -> newest)."""
    values: list[float] = []
    for day_idx in range(30):
        # Smooth cyclic day-of-week + mild upward/downward trend so EWMA & slope behave authentically
        seasonal = 1.0 + amplitude * math.sin((day_idx + phase) * (2.0 * math.pi / 7.0))
        val = max(0.2, round((base_daily + trend_per_day * (day_idx - 15)) * seasonal, 2))
        values.append(val)
    return values


def build_initial_state() -> SimulationState:
    """Create the seeded healthcare supply network matching the Challenge Realistic Example plus regional clinics."""
    facilities = [
        Facility(
            id="FAC-A",
            code="Facility A",
            name="Metro General Hospital",
            facility_type="tertiary_hub",
            region="Central Metro",
            map_x=24.0,
            map_y=68.0,
            lat=37.7749,
            lon=-122.4194,
            cold_chain_storage=True,
            bed_capacity=620,
            contact_lead="Dr. Elena Vance",
        ),
        Facility(
            id="FAC-B",
            code="Facility B",
            name="Northside Regional Medical Center",
            facility_type="regional_center",
            region="Northern Corridor",
            map_x=52.0,
            map_y=26.0,
            lat=37.9735,
            lon=-122.0311,
            cold_chain_storage=True,
            bed_capacity=480,
            contact_lead="Marcus Chen, PharmD",
        ),
        Facility(
            id="FAC-C",
            code="Facility C",
            name="Riverside Community Hospital",
            facility_type="community_hospital",
            region="East Valley",
            map_x=78.0,
            map_y=48.0,
            lat=37.8044,
            lon=-121.8863,
            cold_chain_storage=True,
            bed_capacity=310,
            contact_lead="Dr. Priya Patel",
        ),
        Facility(
            id="FAC-D",
            code="Facility D",
            name="Eastbay Urgent Care Hub",
            facility_type="urgent_care",
            region="South Bay",
            map_x=44.0,
            map_y=76.0,
            lat=37.5485,
            lon=-121.9886,
            cold_chain_storage=True,
            bed_capacity=140,
            contact_lead="Liam O'Connor, RPh",
        ),
        Facility(
            id="FAC-E",
            code="Facility E",
            name="Highland Rural Clinic",
            facility_type="rural_clinic",
            region="Highland Ridge",
            map_x=84.0,
            map_y=18.0,
            lat=38.1245,
            lon=-121.4820,
            cold_chain_storage=True,
            bed_capacity=65,
            contact_lead="Sofia Alvarez, NP",
        ),
    ]

    # Bidirectional route constraints between facilities
    route_defs = [
        ("FAC-A", "FAC-B", 34.0, 1.4, True, 200, 45.0, 0.45),
        ("FAC-A", "FAC-C", 52.0, 2.1, True, 180, 65.0, 0.55),
        ("FAC-A", "FAC-D", 24.0, 0.9, True, 160, 35.0, 0.35),
        ("FAC-A", "FAC-E", 96.0, 3.8, False, 90, 115.0, 0.85),
        ("FAC-B", "FAC-C", 38.0, 1.6, True, 200, 50.0, 0.45),
        ("FAC-B", "FAC-D", 49.0, 2.0, True, 150, 60.0, 0.50),
        ("FAC-B", "FAC-E", 68.0, 2.8, True, 120, 85.0, 0.70),
        ("FAC-C", "FAC-D", 44.0, 1.8, True, 160, 55.0, 0.48),
        ("FAC-C", "FAC-E", 56.0, 2.3, True, 120, 70.0, 0.60),
        ("FAC-D", "FAC-E", 88.0, 3.5, False, 80, 105.0, 0.80),  # Ambient courier only!
    ]
    routes: list[RouteConstraint] = []
    for a, b, dist, hrs, cc, cap, base_cost, per_unit in route_defs:
        routes.append(
            RouteConstraint(
                id=f"RTE-{a}-{b}",
                from_facility_id=a,
                to_facility_id=b,
                distance_km=dist,
                transit_hours=hrs,
                cold_chain_capable=cc,
                max_units_per_trip=cap,
                transfer_cost_base=base_cost,
                cost_per_unit=per_unit,
            )
        )
        routes.append(
            RouteConstraint(
                id=f"RTE-{b}-{a}",
                from_facility_id=b,
                to_facility_id=a,
                distance_km=dist,
                transit_hours=hrs,
                cold_chain_capable=cc,
                max_units_per_trip=cap,
                transfer_cost_base=base_cost,
                cost_per_unit=per_unit,
            )
        )

    # 24 Essential Medicines (Medicine X, Y, Z spotlighted from the challenge scenario + 21 essential WHO meds)
    medicines: list[Medicine] = [
        Medicine(
            id="MED-X",
            sku="WHO-AMX-001",
            display_name="Medicine X",
            generic_name="Amoxicillin-Clavulanate 1.2g IV",
            category="Essential Antibiotics",
            unit_label="vials",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=18.50,
            lead_time_days=4,
            min_order_qty=100,
            pack_size=25,
            is_spotlight=True,
        ),
        Medicine(
            id="MED-Y",
            sku="WHO-INS-002",
            display_name="Medicine Y",
            generic_name="Insulin Glargine 100U/mL",
            category="Endocrine & Metabolic",
            unit_label="pens",
            criticality="life_saving",
            cold_chain_required=True,
            unit_cost=42.00,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=50,
            is_spotlight=True,
        ),
        Medicine(
            id="MED-Z",
            sku="WHO-EPI-003",
            display_name="Medicine Z",
            generic_name="Epinephrine 1mg/mL Auto-Injector",
            category="Emergency & Resuscitation",
            unit_label="units",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=64.00,
            lead_time_days=5,
            min_order_qty=50,
            pack_size=10,
            is_spotlight=True,
        ),
        Medicine(
            id="MED-04",
            sku="WHO-CEF-004",
            display_name="Ceftriaxone 1g IV",
            generic_name="Ceftriaxone Sodium 1g Powder",
            category="Essential Antibiotics",
            unit_label="vials",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=12.00,
            lead_time_days=4,
            min_order_qty=100,
            pack_size=20,
        ),
        Medicine(
            id="MED-05",
            sku="WHO-OXY-005",
            display_name="Oxytocin 10 IU/mL",
            generic_name="Oxytocin Injection USP",
            category="Maternal & Obstetric",
            unit_label="ampoules",
            criticality="life_saving",
            cold_chain_required=True,
            unit_cost=9.50,
            lead_time_days=4,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-06",
            sku="WHO-SAL-006",
            display_name="Salbutamol Inhaler",
            generic_name="Salbutamol Sulfate 100mcg HFA",
            category="Respiratory Care",
            unit_label="inhalers",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=14.00,
            lead_time_days=3,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-07",
            sku="WHO-HEP-007",
            display_name="Heparin Sodium 5000U",
            generic_name="Unfractionated Heparin IV",
            category="Cardiovascular & Anticoagulants",
            unit_label="vials",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=21.00,
            lead_time_days=5,
            min_order_qty=60,
            pack_size=20,
        ),
        Medicine(
            id="MED-08",
            sku="WHO-VAN-008",
            display_name="Vancomycin 1g IV",
            generic_name="Vancomycin Hydrochloride",
            category="Essential Antibiotics",
            unit_label="vials",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=26.50,
            lead_time_days=5,
            min_order_qty=50,
            pack_size=10,
        ),
        Medicine(
            id="MED-09",
            sku="WHO-NAL-009",
            display_name="Naloxone 0.4mg/mL",
            generic_name="Naloxone HCl Rescue Kit",
            category="Emergency & Resuscitation",
            unit_label="vials",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=32.00,
            lead_time_days=3,
            min_order_qty=40,
            pack_size=10,
        ),
        Medicine(
            id="MED-10",
            sku="WHO-PAR-010",
            display_name="Paracetamol 1g IV",
            generic_name="Acetaminophen Infusion 100mL",
            category="Pain & Analgesia",
            unit_label="bottles",
            criticality="standard",
            cold_chain_required=False,
            unit_cost=6.80,
            lead_time_days=2,
            min_order_qty=120,
            pack_size=30,
        ),
        Medicine(
            id="MED-11",
            sku="WHO-OND-011",
            display_name="Ondansetron 4mg IV",
            generic_name="Ondansetron Hydrochloride",
            category="Gastrointestinal",
            unit_label="ampoules",
            criticality="standard",
            cold_chain_required=False,
            unit_cost=5.40,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-12",
            sku="WHO-DEX-012",
            display_name="Dexamethasone 4mg/mL",
            generic_name="Dexamethasone Sodium Phosphate",
            category="Corticosteroids",
            unit_label="vials",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=7.90,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-13",
            sku="WHO-FUR-013",
            display_name="Furosemide 20mg IV",
            generic_name="Furosemide Loop Diuretic",
            category="Cardiovascular & Anticoagulants",
            unit_label="ampoules",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=4.50,
            lead_time_days=3,
            min_order_qty=120,
            pack_size=30,
        ),
        Medicine(
            id="MED-14",
            sku="WHO-MAG-014",
            display_name="Magnesium Sulfate 50%",
            generic_name="Magnesium Sulfate Heptahydrate",
            category="Maternal & Obstetric",
            unit_label="vials",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=8.20,
            lead_time_days=4,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-15",
            sku="WHO-ATR-015",
            display_name="Atropine Sulfate 1mg",
            generic_name="Atropine Sulfate Injection",
            category="Emergency & Resuscitation",
            unit_label="ampoules",
            criticality="life_saving",
            cold_chain_required=False,
            unit_cost=11.00,
            lead_time_days=4,
            min_order_qty=60,
            pack_size=20,
        ),
        Medicine(
            id="MED-16",
            sku="WHO-MET-016",
            display_name="Metformin 500mg",
            generic_name="Metformin Hydrochloride XR",
            category="Endocrine & Metabolic",
            unit_label="packs",
            criticality="standard",
            cold_chain_required=False,
            unit_cost=8.00,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-17",
            sku="WHO-AZI-017",
            display_name="Azithromycin 500mg IV",
            generic_name="Azithromycin Dihydrate",
            category="Essential Antibiotics",
            unit_label="vials",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=15.60,
            lead_time_days=4,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-18",
            sku="WHO-HYD-018",
            display_name="Hydrocortisone 100mg",
            generic_name="Hydrocortisone Sodium Succinate",
            category="Corticosteroids",
            unit_label="vials",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=10.20,
            lead_time_days=4,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-19",
            sku="WHO-LID-019",
            display_name="Lidocaine 2% Inj",
            generic_name="Lidocaine Hydrochloride",
            category="Anesthesia & Surgical",
            unit_label="vials",
            criticality="standard",
            cold_chain_required=False,
            unit_cost=6.10,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-20",
            sku="WHO-MOR-020",
            display_name="Morphine Sulfate 10mg",
            generic_name="Morphine Sulfate Injection",
            category="Pain & Analgesia",
            unit_label="ampoules",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=16.50,
            lead_time_days=5,
            min_order_qty=50,
            pack_size=10,
        ),
        Medicine(
            id="MED-21",
            sku="WHO-OME-021",
            display_name="Omeprazole 40mg IV",
            generic_name="Omeprazole Sodium Lyophilized",
            category="Gastrointestinal",
            unit_label="vials",
            criticality="standard",
            cold_chain_required=False,
            unit_cost=9.00,
            lead_time_days=3,
            min_order_qty=100,
            pack_size=25,
        ),
        Medicine(
            id="MED-22",
            sku="WHO-CIP-022",
            display_name="Ciprofloxacin 200mg IV",
            generic_name="Ciprofloxacin Lactate Infusion",
            category="Essential Antibiotics",
            unit_label="bags",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=13.20,
            lead_time_days=4,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-23",
            sku="WHO-ENX-023",
            display_name="Enoxaparin 40mg",
            generic_name="Enoxaparin Sodium Prefilled",
            category="Cardiovascular & Anticoagulants",
            unit_label="syringes",
            criticality="essential",
            cold_chain_required=False,
            unit_cost=19.80,
            lead_time_days=4,
            min_order_qty=80,
            pack_size=20,
        ),
        Medicine(
            id="MED-24",
            sku="WHO-TET-024",
            display_name="Tetanus Toxoid Vaccine",
            generic_name="Tdap Adsorbed Suspension",
            category="Immunization & Cold-Chain",
            unit_label="doses",
            criticality="essential",
            cold_chain_required=True,
            unit_cost=17.40,
            lead_time_days=5,
            min_order_qty=100,
            pack_size=25,
        ),
    ]

    med_by_id = {m.id: m for m in medicines}
    batches: list[InventoryBatch] = []
    consumption: list[ConsumptionSeries] = []
    batch_seq = 100

    def add_batch(fac_id: str, med_id: str, qty: float, exp_days: int, lot: str | None = None) -> None:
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

    def add_consumption(fac_id: str, med_id: str, base_daily: float, trend: float = 0.0, phase: float = 0.0) -> None:
        consumption.append(
            ConsumptionSeries(
                facility_id=fac_id,
                medicine_id=med_id,
                daily_history=_generate_history(base_daily, trend_per_day=trend, amplitude=0.10, phase=phase),
            )
        )

    # =========================================================================
    # SPOTLIGHT CHALLENGE EXAMPLE: EXACT QUANTITIES FOR FACILITY A, B, C
    # =========================================================================
    # Medicine X: Facility A = 5, Facility B = 100, Facility C = 20
    add_batch("FAC-A", "MED-X", 5, 42, "BX-101")
    add_consumption("FAC-A", "MED-X", base_daily=1.08, trend=0.010, phase=1.0)  # ~1.25/day -> 4.0 days left!

    add_batch("FAC-B", "MED-X", 40, 26, "BX-204")  # 40 units expiring in 26 days!
    add_batch("FAC-B", "MED-X", 60, 95, "BX-209")  # Total at FAC-B = 100 units
    add_consumption("FAC-B", "MED-X", base_daily=1.05, trend=-0.004, phase=2.0)  # Consumes ~27 in 26d -> ~13 units expire!

    add_batch("FAC-C", "MED-X", 20, 68, "BX-302")
    add_consumption("FAC-C", "MED-X", base_daily=1.35, trend=0.0, phase=3.0)

    add_batch("FAC-D", "MED-X", 26, 74, "BX-401")
    add_consumption("FAC-D", "MED-X", base_daily=1.45, trend=0.0, phase=0.5)

    add_batch("FAC-E", "MED-X", 18, 60, "BX-501")
    add_consumption("FAC-E", "MED-X", base_daily=0.95, trend=0.0, phase=1.5)

    # Medicine Y (Cold-chain Insulin): Facility A = 80, Facility B = 10, Facility C = 15
    add_batch("FAC-A", "MED-Y", 80, 64, "BY-105")
    add_consumption("FAC-A", "MED-Y", base_daily=2.65, trend=0.015, phase=0.0)  # ~30d supply (healthy, few spare)

    add_batch("FAC-B", "MED-Y", 10, 52, "BY-201")
    add_consumption("FAC-B", "MED-Y", base_daily=2.10, trend=0.012, phase=2.0)  # ~4.5 days left!

    add_batch("FAC-C", "MED-Y", 15, 58, "BY-301")
    add_consumption("FAC-C", "MED-Y", base_daily=2.65, trend=0.015, phase=1.0)  # ~5.4 days left!

    add_batch("FAC-D", "MED-Y", 14, 49, "BY-401")
    add_consumption("FAC-D", "MED-Y", base_daily=1.60, trend=0.008, phase=3.0)  # ~8.5 days left

    add_batch("FAC-E", "MED-Y", 16, 60, "BY-501")
    add_consumption("FAC-E", "MED-Y", base_daily=1.10, trend=0.0, phase=2.5)  # ~14.5 days left

    # Medicine Z (Epinephrine): Facility A = 20, Facility B = 15, Facility C = 120
    add_batch("FAC-A", "MED-Z", 20, 75, "BZ-102")
    add_consumption("FAC-A", "MED-Z", base_daily=1.65, trend=0.0, phase=1.2)  # ~12 days left

    add_batch("FAC-B", "MED-Z", 15, 65, "BZ-202")
    add_consumption("FAC-B", "MED-Z", base_daily=2.30, trend=0.01, phase=0.4)  # ~6.2 days left (High risk!)

    add_batch("FAC-C", "MED-Z", 45, 24, "BZ-308")  # 45 expiring in 24 days!
    add_batch("FAC-C", "MED-Z", 75, 115, "BZ-315")  # Total at FAC-C = 120 units
    add_consumption("FAC-C", "MED-Z", base_daily=1.45, trend=-0.004, phase=2.2)  # ~35 consumed in 24d -> ~10 units expire!

    add_batch("FAC-D", "MED-Z", 24, 82, "BZ-402")
    add_consumption("FAC-D", "MED-Z", base_daily=1.30, trend=0.0, phase=1.8)

    add_batch("FAC-E", "MED-Z", 18, 90, "BZ-502")
    add_consumption("FAC-E", "MED-Z", base_daily=0.80, trend=0.0, phase=3.1)

    # =========================================================================
    # ADDITIONAL ESSENTIAL MEDICINES (MED-04 .. MED-24)
    # =========================================================================
    # MED-04 Ceftriaxone: Rural Clinic E low (5 days), FAC-A has healthy surplus
    add_batch("FAC-A", "MED-04", 110, 90)
    add_consumption("FAC-A", "MED-04", 2.2)
    add_batch("FAC-B", "MED-04", 75, 85)
    add_consumption("FAC-B", "MED-04", 2.1)
    add_batch("FAC-C", "MED-04", 68, 70)
    add_consumption("FAC-C", "MED-04", 1.8)
    add_batch("FAC-D", "MED-04", 46, 80)
    add_consumption("FAC-D", "MED-04", 1.5)
    add_batch("FAC-E", "MED-04", 11, 55)
    add_consumption("FAC-E", "MED-04", 1.9, trend=0.015)  # ~5.4 days left at Rural Clinic E

    # MED-05 Oxytocin (Cold-Chain!): FAC-D has expiring batch in 16 days! Route D->E lacks cold-chain, so routes to FAC-A/C
    add_batch("FAC-A", "MED-05", 50, 75)
    add_consumption("FAC-A", "MED-05", 2.8)
    add_batch("FAC-B", "MED-05", 45, 80)
    add_consumption("FAC-B", "MED-05", 2.0)
    add_batch("FAC-C", "MED-05", 42, 70)
    add_consumption("FAC-C", "MED-05", 1.8)
    add_batch("FAC-D", "MED-05", 48, 16, "OX-402")
    add_batch("FAC-D", "MED-05", 30, 88, "OX-409")
    add_consumption("FAC-D", "MED-05", 1.2)  # Only consumes ~19 of 48 before day 16 -> ~29 units waste!
    add_batch("FAC-E", "MED-05", 22, 65)
    add_consumption("FAC-E", "MED-05", 0.9)

    # Healthy baseline supplies for MED-06 through MED-24 across all 5 facilities
    healthy_profiles = [
        ("MED-06", (88, 72, 64, 52, 34), (2.4, 2.0, 1.8, 1.4, 0.9)),
        ("MED-07", (76, 68, 52, 42, 28), (2.1, 1.8, 1.5, 1.1, 0.7)),
        ("MED-08", (64, 58, 48, 36, 22), (1.7, 1.5, 1.3, 0.9, 0.6)),
        ("MED-09", (58, 50, 44, 38, 24), (1.4, 1.2, 1.1, 1.0, 0.6)),
        ("MED-10", (140, 118, 95, 78, 48), (3.8, 3.2, 2.6, 2.1, 1.2)),
        ("MED-11", (96, 84, 70, 54, 32), (2.6, 2.2, 1.9, 1.4, 0.8)),
        ("MED-12", (90, 76, 62, 48, 30), (2.5, 2.1, 1.7, 1.3, 0.8)),
        ("MED-13", (104, 88, 74, 56, 36), (2.8, 2.4, 2.0, 1.5, 0.9)),
        ("MED-14", (68, 60, 48, 38, 26), (1.8, 1.6, 1.3, 1.0, 0.6)),
        ("MED-15", (54, 48, 40, 32, 22), (1.4, 1.2, 1.0, 0.8, 0.5)),
        ("MED-16", (120, 102, 86, 68, 44), (3.2, 2.7, 2.3, 1.8, 1.1)),
        ("MED-17", (82, 70, 58, 44, 28), (2.2, 1.9, 1.6, 1.2, 0.7)),
        ("MED-18", (78, 66, 56, 42, 26), (2.0, 1.8, 1.5, 1.1, 0.7)),
        ("MED-19", (110, 94, 78, 62, 38), (2.9, 2.5, 2.1, 1.6, 1.0)),
        ("MED-20", (62, 54, 44, 34, 22), (1.6, 1.4, 1.2, 0.9, 0.5)),
        ("MED-21", (92, 80, 68, 52, 34), (2.5, 2.1, 1.8, 1.4, 0.9)),
        ("MED-22", (80, 68, 58, 44, 28), (2.1, 1.8, 1.5, 1.2, 0.7)),
        ("MED-23", (74, 64, 54, 42, 26), (1.9, 1.7, 1.4, 1.1, 0.7)),
        ("MED-24", (86, 76, 62, 48, 32), (2.2, 1.9, 1.6, 1.3, 0.8)),
    ]

    fac_ids = ["FAC-A", "FAC-B", "FAC-C", "FAC-D", "FAC-E"]
    for idx, (med_id, qtys, burns) in enumerate(healthy_profiles):
        for f_idx, fac_id in enumerate(fac_ids):
            add_batch(fac_id, med_id, qtys[f_idx], 75 + ((idx * 7 + f_idx * 11) % 60))
            add_consumption(fac_id, med_id, burns[f_idx], trend=0.0, phase=(idx + f_idx) * 0.7)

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
