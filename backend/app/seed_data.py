"""Static reference catalog and deterministic seed tables for Project MedSupply."""

from __future__ import annotations

# (id, code, name, facility_type, region, map_x, map_y, lat, lon, cold_chain, beds, lead)
FACILITY_SPECS: tuple[tuple[str, str, str, str, str, float, float, float, float, bool, int, str], ...] = (
    ("FAC-A", "Facility A", "Metro General Hospital", "tertiary_hub", "Central Metro", 24.0, 68.0, 37.7749, -122.4194, True, 620, "Dr. Elena Vance"),
    ("FAC-B", "Facility B", "Northside Regional Medical Center", "regional_center", "Northern Corridor", 52.0, 26.0, 37.9735, -122.0311, True, 480, "Marcus Chen, PharmD"),
    ("FAC-C", "Facility C", "Riverside Community Hospital", "community_hospital", "East Valley", 78.0, 48.0, 37.8044, -121.8863, True, 310, "Dr. Priya Patel"),
    ("FAC-D", "Facility D", "Eastbay Urgent Care Hub", "urgent_care", "South Bay", 44.0, 76.0, 37.5485, -121.9886, True, 140, "Liam O'Connor, RPh"),
    ("FAC-E", "Facility E", "Highland Rural Clinic", "rural_clinic", "Highland Ridge", 84.0, 18.0, 38.1245, -121.4820, True, 65, "Sofia Alvarez, NP"),
)

# (from_id, to_id, distance_km, transit_hours, cold_chain_capable, max_units, base_cost, cost_per_unit)
ROUTE_SPECS: tuple[tuple[str, str, float, float, bool, int, float, float], ...] = (
    ("FAC-A", "FAC-B", 34.0, 1.4, True, 200, 45.0, 0.45),
    ("FAC-A", "FAC-C", 52.0, 2.1, True, 180, 65.0, 0.55),
    ("FAC-A", "FAC-D", 24.0, 0.9, True, 160, 35.0, 0.35),
    ("FAC-A", "FAC-E", 96.0, 3.8, False, 90, 115.0, 0.85),
    ("FAC-B", "FAC-C", 38.0, 1.6, True, 200, 50.0, 0.45),
    ("FAC-B", "FAC-D", 49.0, 2.0, True, 150, 60.0, 0.50),
    ("FAC-B", "FAC-E", 68.0, 2.8, True, 120, 85.0, 0.70),
    ("FAC-C", "FAC-D", 44.0, 1.8, True, 160, 55.0, 0.48),
    ("FAC-C", "FAC-E", 56.0, 2.3, True, 120, 70.0, 0.60),
    ("FAC-D", "FAC-E", 88.0, 3.5, False, 80, 105.0, 0.80),
)

# (id, sku, display_name, generic_name, category, unit_label, criticality, cold_chain, unit_cost, lead_days, moq, pack, spotlight)
MEDICINE_SPECS: tuple[tuple[str, str, str, str, str, str, str, bool, float, int, int, int, bool], ...] = (
    ("MED-X", "WHO-AMX-001", "Medicine X", "Amoxicillin-Clavulanate 1.2g IV", "Essential Antibiotics", "vials", "life_saving", False, 18.50, 4, 100, 25, True),
    ("MED-Y", "WHO-INS-002", "Medicine Y", "Insulin Glargine 100U/mL", "Endocrine & Metabolic", "pens", "life_saving", True, 42.00, 3, 100, 50, True),
    ("MED-Z", "WHO-EPI-003", "Medicine Z", "Epinephrine 1mg/mL Auto-Injector", "Emergency & Resuscitation", "units", "life_saving", False, 64.00, 5, 50, 10, True),
    ("MED-04", "WHO-CEF-004", "Ceftriaxone 1g IV", "Ceftriaxone Sodium 1g Powder", "Essential Antibiotics", "vials", "essential", False, 12.00, 4, 100, 20, False),
    ("MED-05", "WHO-OXY-005", "Oxytocin 10 IU/mL", "Oxytocin Injection USP", "Maternal & Obstetric", "ampoules", "life_saving", True, 9.50, 4, 100, 25, False),
    ("MED-06", "WHO-SAL-006", "Salbutamol Inhaler", "Salbutamol Sulfate 100mcg HFA", "Respiratory Care", "inhalers", "essential", False, 14.00, 3, 80, 20, False),
    ("MED-07", "WHO-HEP-007", "Heparin Sodium 5000U", "Unfractionated Heparin IV", "Cardiovascular & Anticoagulants", "vials", "life_saving", False, 21.00, 5, 60, 20, False),
    ("MED-08", "WHO-VAN-008", "Vancomycin 1g IV", "Vancomycin Hydrochloride", "Essential Antibiotics", "vials", "essential", False, 26.50, 5, 50, 10, False),
    ("MED-09", "WHO-NAL-009", "Naloxone 0.4mg/mL", "Naloxone HCl Rescue Kit", "Emergency & Resuscitation", "vials", "life_saving", False, 32.00, 3, 40, 10, False),
    ("MED-10", "WHO-PAR-010", "Paracetamol 1g IV", "Acetaminophen Infusion 100mL", "Pain & Analgesia", "bottles", "standard", False, 6.80, 2, 120, 30, False),
    ("MED-11", "WHO-OND-011", "Ondansetron 4mg IV", "Ondansetron Hydrochloride", "Gastrointestinal", "ampoules", "standard", False, 5.40, 3, 100, 25, False),
    ("MED-12", "WHO-DEX-012", "Dexamethasone 4mg/mL", "Dexamethasone Sodium Phosphate", "Corticosteroids", "vials", "essential", False, 7.90, 3, 100, 25, False),
    ("MED-13", "WHO-FUR-013", "Furosemide 20mg IV", "Furosemide Loop Diuretic", "Cardiovascular & Anticoagulants", "ampoules", "essential", False, 4.50, 3, 120, 30, False),
    ("MED-14", "WHO-MAG-014", "Magnesium Sulfate 50%", "Magnesium Sulfate Heptahydrate", "Maternal & Obstetric", "vials", "life_saving", False, 8.20, 4, 80, 20, False),
    ("MED-15", "WHO-ATR-015", "Atropine Sulfate 1mg", "Atropine Sulfate Injection", "Emergency & Resuscitation", "ampoules", "life_saving", False, 11.00, 4, 60, 20, False),
    ("MED-16", "WHO-MET-016", "Metformin 500mg", "Metformin Hydrochloride XR", "Endocrine & Metabolic", "packs", "standard", False, 8.00, 3, 100, 25, False),
    ("MED-17", "WHO-AZI-017", "Azithromycin 500mg IV", "Azithromycin Dihydrate", "Essential Antibiotics", "vials", "essential", False, 15.60, 4, 80, 20, False),
    ("MED-18", "WHO-HYD-018", "Hydrocortisone 100mg", "Hydrocortisone Sodium Succinate", "Corticosteroids", "vials", "essential", False, 10.20, 4, 80, 20, False),
    ("MED-19", "WHO-LID-019", "Lidocaine 2% Inj", "Lidocaine Hydrochloride", "Anesthesia & Surgical", "vials", "standard", False, 6.10, 3, 100, 25, False),
    ("MED-20", "WHO-MOR-020", "Morphine Sulfate 10mg", "Morphine Sulfate Injection", "Pain & Analgesia", "ampoules", "essential", False, 16.50, 5, 50, 10, False),
    ("MED-21", "WHO-OME-021", "Omeprazole 40mg IV", "Omeprazole Sodium Lyophilized", "Gastrointestinal", "vials", "standard", False, 9.00, 3, 100, 25, False),
    ("MED-22", "WHO-CIP-022", "Ciprofloxacin 200mg IV", "Ciprofloxacin Lactate Infusion", "Essential Antibiotics", "bags", "essential", False, 13.20, 4, 80, 20, False),
    ("MED-23", "WHO-ENX-023", "Enoxaparin 40mg", "Enoxaparin Sodium Prefilled", "Cardiovascular & Anticoagulants", "syringes", "essential", False, 19.80, 4, 80, 20, False),
    ("MED-24", "WHO-TET-024", "Tetanus Toxoid Vaccine", "Tdap Adsorbed Suspension", "Immunization & Cold-Chain", "doses", "essential", True, 17.40, 5, 100, 25, False),
)

# (facility_id, medicine_id, batches: [(qty, exp_days, lot_override)], consumption: (base_daily, trend, phase))
SPECIAL_STOCK_SPECS: tuple[
    tuple[str, str, tuple[tuple[int, int, str | None], ...], tuple[float, float, float]],
    ...,
] = (
    # Medicine X: Facility A = 5, Facility B = 100, Facility C = 20
    ("FAC-A", "MED-X", ((5, 42, "BX-101"),), (1.08, 0.010, 1.0)),
    ("FAC-B", "MED-X", ((40, 26, "BX-204"), (60, 95, "BX-209")), (1.05, -0.004, 2.0)),
    ("FAC-C", "MED-X", ((20, 68, "BX-302"),), (1.35, 0.0, 3.0)),
    ("FAC-D", "MED-X", ((26, 74, "BX-401"),), (1.45, 0.0, 0.5)),
    ("FAC-E", "MED-X", ((18, 60, "BX-501"),), (0.95, 0.0, 1.5)),
    # Medicine Y (Cold-chain Insulin): Facility A = 80, Facility B = 10, Facility C = 15
    ("FAC-A", "MED-Y", ((80, 64, "BY-105"),), (2.65, 0.015, 0.0)),
    ("FAC-B", "MED-Y", ((10, 52, "BY-201"),), (2.10, 0.012, 2.0)),
    ("FAC-C", "MED-Y", ((15, 58, "BY-301"),), (2.65, 0.015, 1.0)),
    ("FAC-D", "MED-Y", ((14, 49, "BY-401"),), (1.60, 0.008, 3.0)),
    ("FAC-E", "MED-Y", ((16, 60, "BY-501"),), (1.10, 0.0, 2.5)),
    # Medicine Z (Epinephrine): Facility A = 20, Facility B = 15, Facility C = 120
    ("FAC-A", "MED-Z", ((20, 75, "BZ-102"),), (1.65, 0.0, 1.2)),
    ("FAC-B", "MED-Z", ((15, 65, "BZ-202"),), (2.30, 0.01, 0.4)),
    ("FAC-C", "MED-Z", ((45, 24, "BZ-308"), (75, 115, "BZ-315")), (1.45, -0.004, 2.2)),
    ("FAC-D", "MED-Z", ((24, 82, "BZ-402"),), (1.30, 0.0, 1.8)),
    ("FAC-E", "MED-Z", ((18, 90, "BZ-502"),), (0.80, 0.0, 3.1)),
    # MED-04 Ceftriaxone: Rural Clinic E low (~5d left)
    ("FAC-A", "MED-04", ((110, 90, None),), (2.2, 0.0, 0.0)),
    ("FAC-B", "MED-04", ((75, 85, None),), (2.1, 0.0, 0.0)),
    ("FAC-C", "MED-04", ((68, 70, None),), (1.8, 0.0, 0.0)),
    ("FAC-D", "MED-04", ((46, 80, None),), (1.5, 0.0, 0.0)),
    ("FAC-E", "MED-04", ((11, 55, None),), (1.9, 0.015, 0.0)),
    # MED-05 Oxytocin (Cold-Chain): FAC-D expiring batch in 16 days
    ("FAC-A", "MED-05", ((50, 75, None),), (2.8, 0.0, 0.0)),
    ("FAC-B", "MED-05", ((45, 80, None),), (2.0, 0.0, 0.0)),
    ("FAC-C", "MED-05", ((42, 70, None),), (1.8, 0.0, 0.0)),
    ("FAC-D", "MED-05", ((48, 16, "OX-402"), (30, 88, "OX-409")), (1.2, 0.0, 0.0)),
    ("FAC-E", "MED-05", ((22, 65, None),), (0.9, 0.0, 0.0)),
)

# Healthy baseline supplies for MED-06 through MED-24 across all 5 facilities
HEALTHY_PROFILES: tuple[tuple[str, tuple[int, int, int, int, int], tuple[float, float, float, float, float]], ...] = (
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
)
