import type {
  AIStatus,
  CopilotResponse,
  DashboardPayload,
  EngineSettings,
  PredictionDetailPayload,
} from '../types/supply';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const target = url.startsWith('http') ? url : `${API_BASE}${url}`;
  const res = await fetch(target, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export const api = {
  getDashboard: () => request<DashboardPayload>('/api/dashboard'),

  getPredictionDetail: (facilityId: string, medicineId: string) =>
    request<PredictionDetailPayload>(`/api/predictions/${facilityId}/${medicineId}`),

  approveTransfer: (transferId: string, authorizedBy: string, notes?: string) =>
    request<DashboardPayload>(`/api/transfers/${transferId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ authorized_by: authorizedBy, notes }),
    }),

  completeTransfer: (transferId: string) =>
    request<DashboardPayload>(`/api/transfers/${transferId}/complete`, {
      method: 'POST',
    }),

  rejectTransfer: (transferId: string, authorizedBy: string, notes?: string) =>
    request<DashboardPayload>(`/api/transfers/${transferId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ authorized_by: authorizedBy, notes }),
    }),

  checkOrExecuteCustomTransfer: (payload: {
    medicine_id: string;
    from_facility_id: string;
    to_facility_id: string;
    quantity: number;
    authorized_by: string;
    execute_immediately: boolean;
  }) =>
    request<{
      feasible: boolean;
      warnings: string[];
      checks: { name: string; passed: boolean; detail: string }[];
      donor_days_after: number;
      recipient_days_before: number;
      recipient_days_after: number;
      estimated_cost: number;
      transit_hours: number;
      dashboard?: DashboardPayload | null;
    }>('/api/redistribution/custom', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  placeOrder: (payload: {
    medicine_id: string;
    target_facility_id: string;
    quantity: number;
    approved_by: string;
  }) =>
    request<DashboardPayload>('/api/procurement/order', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  receiveOrder: (poId: string) =>
    request<DashboardPayload>(`/api/procurement/${poId}/receive`, {
      method: 'POST',
    }),

  adjustBatch: (payload: {
    facility_id: string;
    medicine_id: string;
    lot_number: string;
    quantity: number;
    days_until_expiry: number;
  }) =>
    request<DashboardPayload>('/api/inventory/batch', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  logConsumption: (payload: {
    facility_id: string;
    medicine_id: string;
    units_consumed: number;
  }) =>
    request<DashboardPayload>('/api/inventory/consume', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  advanceSimulation: (days: number) =>
    request<DashboardPayload>('/api/simulation/advance', {
      method: 'POST',
      body: JSON.stringify({ days }),
    }),

  applyScenario: (scenario: 'baseline' | 'flu_surge' | 'supplier_disruption' | 'expiry_crisis') =>
    request<DashboardPayload>('/api/simulation/scenario', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),

  resetBaseline: () =>
    request<DashboardPayload>('/api/simulation/reset', {
      method: 'POST',
    }),

  updateSettings: (settings: EngineSettings) =>
    request<DashboardPayload>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),

  askCopilot: (question: string) =>
    request<CopilotResponse>('/api/copilot/ask', {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),

  getAIStatus: () => request<AIStatus>('/api/ai/status'),

  configureAI: (apiKey: string, model: string, adminToken?: string) => {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    const trimmedToken = adminToken?.trim();
    if (trimmedToken) {
      headers['X-Admin-Token'] = trimmedToken;
    }
    return request<AIStatus>('/api/ai/configure', {
      method: 'POST',
      headers,
      body: JSON.stringify({ api_key: apiKey, model }),
    });
  },

  exportReport: () => request<Record<string, unknown>>('/api/reports/export'),
};
