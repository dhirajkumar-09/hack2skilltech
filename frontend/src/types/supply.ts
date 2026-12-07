export type NavTab =
  | 'dashboard'
  | 'inventory'
  | 'predictions'
  | 'redistribution'
  | 'procurement'
  | 'reports'
  | 'settings';

export type RiskLevel = 'critical' | 'high' | 'moderate' | 'healthy';

export interface EngineSettings {
  ewma_alpha: number;
  service_level_z: number;
  stockout_critical_days: number;
  stockout_high_days: number;
  expiry_warning_days: number;
  target_coverage_days: number;
  enforce_cold_chain: boolean;
  demand_multiplier: number;
  lead_time_multiplier: number;
  active_scenario: string;
}

export interface KPIs {
  total_medicines_tracked: number;
  total_units_network: number;
  at_risk_stockout_count: number;
  at_risk_facility_alerts: number;
  expiring_soon_count: number;
  projected_waste_units: number;
  waste_financial_risk: number;
  suggested_transfers_count: number;
  suggested_transfer_units: number;
  active_in_transit_count: number;
  recommended_po_count: number;
  cumulative_stockouts_prevented: number;
  cumulative_expiry_units_saved: number;
  cumulative_cost_savings: number;
}

export interface FacilityNode {
  id: string;
  code: string;
  name: string;
  facility_type: string;
  region: string;
  map_x: number;
  map_y: number;
  cold_chain_storage: boolean;
  bed_capacity: number;
  contact_lead: string;
  status: 'at_risk' | 'surplus' | 'balanced';
  total_units: number;
  critical_count: number;
  projected_waste_units: number;
  worst_cell: {
    medicine_id: string;
    medicine_name: string;
    stock: number;
    days_until_stockout: number;
  };
  top_surplus_cell: {
    medicine_id: string;
    medicine_name: string;
    stock: number;
    days_until_stockout: number;
  };
}

export interface RouteConstraint {
  id: string;
  from_facility_id: string;
  to_facility_id: string;
  distance_km: number;
  transit_hours: number;
  cold_chain_capable: boolean;
  max_units_per_trip: number;
  transfer_cost_base: number;
  cost_per_unit: number;
}

export interface Medicine {
  id: string;
  sku: string;
  display_name: string;
  generic_name: string;
  category: string;
  unit_label: string;
  criticality: 'essential' | 'life_saving' | 'standard';
  cold_chain_required: boolean;
  unit_cost: number;
  lead_time_days: number;
  min_order_qty: number;
  pack_size: number;
  is_spotlight: boolean;
}

export interface InventoryBatch {
  id: string;
  facility_id: string;
  medicine_id: string;
  lot_number: string;
  quantity: number;
  days_until_expiry: number;
  unit_cost: number;
  received_day: number;
}

export interface MatrixCell {
  facility_id: string;
  facility_code: string;
  stock: number;
  avg_daily_demand: number;
  trend_pct_7d: number;
  safety_stock: number;
  reorder_point: number;
  days_until_stockout: number;
  risk_level: RiskLevel;
  expiring_soon_units: number;
  projected_waste_units: number;
  earliest_expiry_days: number | null;
  incoming_transfer_units: number;
  incoming_po_units: number;
  batches: InventoryBatch[];
}

export interface InventoryRow extends Medicine {
  total_network_stock: number;
  facilities: Record<string, MatrixCell>;
}

export interface TrajectoryPoint {
  day: number;
  projected_stock: number;
  lower_bound: number;
  upper_bound: number;
  expired_today: number;
}

export interface FacilityForecast {
  facility_code: string;
  facility_name: string;
  current_stock: number;
  avg_daily_demand: number;
  days_until_stockout: number;
  risk_level: RiskLevel;
  trajectory_with_action: TrajectoryPoint[];
  trajectory_without_action: TrajectoryPoint[];
}

export interface MedicineForecast {
  medicine_id: string;
  display_name: string;
  generic_name: string;
  focus_facility_id: string;
  focus_facility_code: string;
  days_until_stockout: number;
  risk_level: RiskLevel;
  trajectory_with_action: TrajectoryPoint[];
  trajectory_without_action: TrajectoryPoint[];
  per_facility: Record<string, FacilityForecast>;
}

export interface AIRecommendation {
  id: string;
  kind: 'stockout' | 'redistribution' | 'procurement' | 'expiry';
  severity: 'critical' | 'high' | 'action' | 'procurement' | 'warning';
  title: string;
  subtitle: string;
  action_label: string;
  medicine_id: string;
  facility_id: string;
  linked_transfer_id?: string | null;
  linked_po_id?: string | null;
  why: string;
  affected: string;
  recommended_action: string;
  impact_metrics: Record<string, number>;
}

export interface ExpiryAlert {
  batch_id: string;
  lot_number: string;
  facility_id: string;
  facility_code: string;
  facility_name: string;
  medicine_id: string;
  medicine_name: string;
  generic_name: string;
  cold_chain_required: boolean;
  quantity: number;
  days_until_expiry: number;
  facility_daily_burn: number;
  projected_waste_units: number;
  waste_value: number;
  severity: 'critical' | 'warning';
  action_type: 'redistribute' | 'fefo_priority' | 'monitor';
  recommended_action: string;
}

export interface ConstraintCheck {
  name: string;
  passed: boolean;
  detail: string;
}

export interface TransferRecord {
  id: string;
  medicine_id: string;
  from_facility_id: string;
  to_facility_id: string;
  batch_id: string;
  lot_number: string;
  quantity: number;
  distance_km: number;
  transit_hours: number;
  cold_chain_verified: boolean;
  estimated_transfer_cost: number;
  recipient_days_before: number;
  recipient_days_after: number;
  expiry_units_saved: number;
  value_saved: number;
  ai_confidence: number;
  utility_score: number;
  status: 'proposed' | 'approved' | 'in_transit' | 'completed' | 'rejected';
  explanation: string;
  causal_factors: string[];
  constraint_checks: ConstraintCheck[];
  created_day: number;
  eta_day?: number | null;
  authorized_by?: string | null;
  notes?: string | null;
}

export interface PurchaseOrderRecord {
  id: string;
  medicine_id: string;
  target_facility_id: string;
  quantity: number;
  lead_time_days: number;
  estimated_cost: number;
  urgency: 'emergency' | 'high' | 'scheduled';
  status: 'recommended' | 'ordered' | 'in_transit' | 'received' | 'deferred';
  reorder_point: number;
  net_regional_stock: number;
  covered_by_transfer_units: number;
  stockout_if_not_ordered_days: number;
  explanation: string;
  causal_factors: string[];
  created_day: number;
  eta_day?: number | null;
  approved_by?: string | null;
}

export interface AuditLogEntry {
  id: string;
  day: number;
  timestamp: string;
  action_type: string;
  actor: string;
  summary: string;
  details: string;
  impact_value?: number | null;
}

export interface ConstraintNote {
  medicine_id: string;
  medicine_name: string;
  from: string;
  to: string;
  reason: string;
}

export interface DashboardPayload {
  current_day: number;
  scenario_name: string;
  settings: EngineSettings;
  kpis: KPIs;
  facilities: FacilityNode[];
  routes: RouteConstraint[];
  medicines: Medicine[];
  inventory_matrix: InventoryRow[];
  forecast_series: Record<string, MedicineForecast>;
  ai_recommendations: AIRecommendation[];
  expiry_alerts: ExpiryAlert[];
  transfers: TransferRecord[];
  constraint_notes: ConstraintNote[];
  purchase_orders: PurchaseOrderRecord[];
  audit_log: AuditLogEntry[];
}

export interface PredictionDetailPayload {
  facility: FacilityNode;
  medicine: Medicine;
  historical_30d: number[];
  ewma_daily: number;
  avg_7d: number;
  avg_21d: number;
  trend_pct_7d: number;
  volatility: number;
  safety_stock: number;
  reorder_point: number;
  current_stock: number;
  days_until_stockout: number;
  days_until_stockout_no_action: number;
  risk_level: RiskLevel;
  projected_waste_units: number;
  trajectory_with_action: TrajectoryPoint[];
  trajectory_without_action: TrajectoryPoint[];
}

export interface CopilotResponse {
  answer: string;
  highlights: string[];
  suggested_route: string;
  engine_source?: 'gemini_live' | 'local_engine' | 'local_fallback';
  model?: string;
  fallback_reason?: string;
}

export interface AIStatus {
  configured: boolean;
  connected: boolean;
  mode: 'gemini_live' | 'local_engine' | 'local_fallback';
  model: string;
  masked_key: string;
  status_code: number | null;
  message: string;
}
