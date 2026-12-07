"""Pydantic domain and API models for Project MedSupply."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


RiskLevel = Literal["critical", "high", "moderate", "healthy"]
TransferStatus = Literal["proposed", "approved", "in_transit", "completed", "rejected"]
ProcurementStatus = Literal["recommended", "ordered", "in_transit", "received", "deferred"]
AuditActionType = Literal[
    "transfer_approved",
    "transfer_rejected",
    "transfer_completed",
    "po_placed",
    "po_received",
    "inventory_adjusted",
    "consumption_logged",
    "simulation_advanced",
    "scenario_applied",
    "settings_updated",
    "system_reset",
]


class Facility(BaseModel):
    id: str
    code: str  # e.g., "Facility A"
    name: str
    facility_type: Literal["tertiary_hub", "regional_center", "community_hospital", "urgent_care", "rural_clinic"]
    region: str
    # Normalized 0-100 coordinates for interactive network map + real km geo
    map_x: float
    map_y: float
    lat: float
    lon: float
    cold_chain_storage: bool = True
    bed_capacity: int
    contact_lead: str


class RouteConstraint(BaseModel):
    id: str
    from_facility_id: str
    to_facility_id: str
    distance_km: float
    transit_hours: float
    cold_chain_capable: bool
    max_units_per_trip: int
    transfer_cost_base: float
    cost_per_unit: float


class Medicine(BaseModel):
    id: str
    sku: str
    display_name: str  # e.g., "Medicine X"
    generic_name: str  # e.g., "Amoxicillin-Clavulanate 1.2g IV"
    category: str
    unit_label: str
    criticality: Literal["essential", "life_saving", "standard"]
    cold_chain_required: bool
    unit_cost: float
    emergency_surcharge_pct: float = 0.35
    lead_time_days: int
    min_order_qty: int
    pack_size: int
    is_spotlight: bool = False


class InventoryBatch(BaseModel):
    id: str
    facility_id: str
    medicine_id: str
    lot_number: str
    quantity: float
    days_until_expiry: int
    unit_cost: float
    received_day: int = 0


class ConsumptionSeries(BaseModel):
    facility_id: str
    medicine_id: str
    # Last 30 days oldest -> newest (day -29 .. day 0)
    daily_history: list[float]


class TransferRecord(BaseModel):
    id: str
    medicine_id: str
    from_facility_id: str
    to_facility_id: str
    batch_id: str
    lot_number: str
    quantity: int
    distance_km: float
    transit_hours: float
    cold_chain_verified: bool
    estimated_transfer_cost: float
    recipient_days_before: float
    recipient_days_after: float
    expiry_units_saved: int
    value_saved: float
    ai_confidence: float
    utility_score: float
    status: TransferStatus
    explanation: str
    causal_factors: list[str]
    constraint_checks: list[dict[str, object]]
    created_day: int
    eta_day: Optional[int] = None
    authorized_by: Optional[str] = None
    notes: Optional[str] = None


class PurchaseOrderRecord(BaseModel):
    id: str
    medicine_id: str
    target_facility_id: str
    quantity: int
    lead_time_days: int
    estimated_cost: float
    urgency: Literal["emergency", "high", "scheduled"]
    status: ProcurementStatus
    reorder_point: float
    net_regional_stock: float
    covered_by_transfer_units: int = 0
    stockout_if_not_ordered_days: float
    explanation: str
    causal_factors: list[str]
    created_day: int
    eta_day: Optional[int] = None
    approved_by: Optional[str] = None


class EngineSettings(BaseModel):
    ewma_alpha: float = Field(default=0.28, ge=0.05, le=0.8)
    service_level_z: float = Field(default=1.65, ge=1.0, le=2.58)
    stockout_critical_days: int = Field(default=4, ge=1, le=10)
    stockout_high_days: int = Field(default=7, ge=2, le=21)
    expiry_warning_days: int = Field(default=30, ge=7, le=90)
    target_coverage_days: int = Field(default=28, ge=10, le=60)
    enforce_cold_chain: bool = True
    demand_multiplier: float = Field(default=1.0, ge=0.5, le=2.5)
    lead_time_multiplier: float = Field(default=1.0, ge=0.5, le=3.0)
    active_scenario: str = "baseline"


class AuditLogEntry(BaseModel):
    id: str
    day: int
    timestamp: str
    action_type: AuditActionType
    actor: str
    summary: str
    details: str
    impact_value: Optional[float] = None


class SimulationState(BaseModel):
    current_day: int = 0
    scenario_name: str = "Challenge Baseline (Regional 5-Facility Network)"
    facilities: list[Facility]
    routes: list[RouteConstraint]
    medicines: list[Medicine]
    batches: list[InventoryBatch]
    consumption: list[ConsumptionSeries]
    transfers: list[TransferRecord]
    purchase_orders: list[PurchaseOrderRecord]
    settings: EngineSettings
    audit_log: list[AuditLogEntry]
    cumulative_stockouts_prevented: int = 0
    cumulative_expiry_units_saved: int = 0
    cumulative_cost_savings: float = 0.0


# Request Payloads
class TransferDecisionRequest(BaseModel):
    authorized_by: str = Field(default="Dr. Elena Vance (Chief Pharmacist)", min_length=1, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class CustomTransferRequest(BaseModel):
    medicine_id: str = Field(min_length=1, max_length=40)
    from_facility_id: str = Field(min_length=1, max_length=40)
    to_facility_id: str = Field(min_length=1, max_length=40)
    quantity: int = Field(gt=0, le=100_000)
    authorized_by: str = Field(default="Dr. Elena Vance (Chief Pharmacist)", min_length=1, max_length=120)
    execute_immediately: bool = False


class PlaceOrderRequest(BaseModel):
    medicine_id: str = Field(min_length=1, max_length=40)
    target_facility_id: str = Field(min_length=1, max_length=40)
    quantity: int = Field(gt=0, le=1_000_000)
    approved_by: str = Field(default="Procurement Lead", min_length=1, max_length=120)


class AdjustBatchRequest(BaseModel):
    facility_id: str = Field(min_length=1, max_length=40)
    medicine_id: str = Field(min_length=1, max_length=40)
    lot_number: str = Field(min_length=1, max_length=64)
    quantity: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    days_until_expiry: int = Field(ge=1, le=730)


class LogConsumptionRequest(BaseModel):
    facility_id: str = Field(min_length=1, max_length=40)
    medicine_id: str = Field(min_length=1, max_length=40)
    units_consumed: float = Field(gt=0, le=100_000, allow_inf_nan=False)


class AdvanceSimulationRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=14)


class ApplyScenarioRequest(BaseModel):
    scenario: Literal["baseline", "flu_surge", "supplier_disruption", "expiry_crisis"]


class CopilotQueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class ConfigureAIRequest(BaseModel):
    api_key: str = Field(min_length=10, max_length=256)
    model: Optional[str] = Field(default="gemini-2.5-flash", min_length=3, max_length=64)
