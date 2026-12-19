import { useEffect, useState } from 'react';
import { Bot, Sparkles } from 'lucide-react';
import { api } from './api/client';
import { CopilotDrawer } from './components/CopilotDrawer';
import { DecisionModal } from './components/DecisionModal';
import { Sidebar } from './components/Sidebar';
import { DashboardView } from './pages/DashboardView';
import { InventoryView } from './pages/InventoryView';
import { PredictionsView } from './pages/PredictionsView';
import { ProcurementView } from './pages/ProcurementView';
import { RedistributionView } from './pages/RedistributionView';
import { ReportsView } from './pages/ReportsView';
import { SettingsView } from './pages/SettingsView';
import type { AIRecommendation, AIStatus, DashboardPayload, EngineSettings, NavTab } from './types/supply';

const TAB_TITLES: Record<NavTab, string> = {
  dashboard: 'Executive Intelligence Overview',
  inventory: 'Digital Inventory & Batch Matrix',
  predictions: 'Predictive Stockout & Expiry Intelligence',
  redistribution: 'Smart Resource Redistribution',
  procurement: 'Intelligent Procurement Planning',
  reports: 'Executive Reports & Audit Trail',
  settings: 'AI Calibration, LLM Key & Scenario Lab',
};

export function App() {
  const [data, setData] = useState<DashboardPayload | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [activeDecision, setActiveDecision] = useState<AIRecommendation | null>(null);
  const [copilotOpen, setCopilotOpen] = useState(false);

  const showToast = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(null), 4000);
  };

  useEffect(() => {
    api
      .getDashboard()
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load MedSupply API'));
    api.getAIStatus().then(setAiStatus).catch(() => {});
  }, []);

  const runAction = async (fn: () => Promise<DashboardPayload>, successMsg?: string) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await fn();
      setData(updated);
      if (successMsg) showToast(successMsg);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Operation failed');
    } finally {
      setBusy(false);
    }
  };

  if (!data && !error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#060d1b] text-sky-300 text-sm font-semibold">
        Initializing Project MedSupply AI Intelligence Engine...
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#060d1b] p-6">
        <div className="glass-panel rounded-2xl p-6 max-w-md text-center space-y-3">
          <h2 className="text-lg font-bold text-rose-300">Backend Connection Unavailable</h2>
          <p className="text-xs text-slate-300">{error}</p>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 rounded-xl bg-sky-500 text-slate-950 font-bold text-xs cursor-pointer"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#060d1b] text-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-xl focus:bg-sky-500 focus:text-slate-950 focus:font-bold focus:text-xs"
      >
        Skip to main content
      </a>
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        currentDay={data.current_day}
        scenarioName={data.scenario_name}
        transferCount={data.kpis.suggested_transfers_count}
        poCount={data.kpis.recommended_po_count}
        onAdvanceDay={() => runAction(() => api.advanceSimulation(1), 'Simulated +1 day across all facilities.')}
        onOpenCopilot={() => setCopilotOpen(true)}
        busy={busy}
      />

      <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 p-4 md:p-6 lg:p-7 overflow-x-hidden">
        {/* Top Utility & Live AI Engine Strip */}
        <header className="mb-4 rounded-2xl border border-sky-400/15 bg-slate-900/55 backdrop-blur-md px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-xs">
            <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" aria-hidden="true" />
            <span className="font-bold text-white tracking-tight">{TAB_TITLES[activeTab]}</span>
            <span className="hidden sm:inline text-slate-400">·</span>
            <span className="hidden sm:inline font-mono-num text-sky-300">Day {data.current_day}</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {aiStatus && (
              <button
                type="button"
                onClick={() => setActiveTab('settings')}
                title={aiStatus.message}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold border transition cursor-pointer ${
                  aiStatus.connected
                    ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-200 hover:bg-emerald-500/25'
                    : 'bg-sky-500/15 border-sky-400/35 text-sky-200 hover:bg-sky-500/25'
                }`}
              >
                <Sparkles className="w-3 h-3" aria-hidden="true" />
                <span>
                  {aiStatus.connected ? `Live AI (${aiStatus.model})` : 'Local AI Engine Active'}
                </span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setCopilotOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/40 text-xs font-semibold text-white transition cursor-pointer"
            >
              <Bot className="w-3.5 h-3.5 text-sky-300" aria-hidden="true" />
              <span>AI Copilot</span>
            </button>
          </div>
        </header>

        {toast && (
          <div
            role="status"
            aria-live="polite"
            className="mb-4 px-4 py-2.5 rounded-xl bg-emerald-500/20 border border-emerald-400/45 text-emerald-200 text-xs font-semibold flex items-center justify-between"
          >
            <span>{toast}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              className="text-emerald-300 hover:text-white cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}
        {error && (
          <div
            role="alert"
            aria-live="assertive"
            className="mb-4 px-4 py-2.5 rounded-xl bg-rose-500/20 border border-rose-400/45 text-rose-200 text-xs font-semibold"
          >
            {error}
          </div>
        )}

        {activeTab === 'dashboard' && (
          <DashboardView
            data={data}
            onNavigate={setActiveTab}
            onInspectDecision={setActiveDecision}
            onApplyScenario={(s) => runAction(() => api.applyScenario(s), `Scenario applied: ${s.replace('_', ' ')}`)}
            onReset={() => runAction(() => api.resetBaseline(), 'Reset to Challenge Baseline network.')}
            busy={busy}
          />
        )}

        {activeTab === 'inventory' && (
          <InventoryView
            data={data}
            onAdjustBatch={(p) => runAction(() => api.adjustBatch(p), `Updated lot ${p.lot_number}.`)}
            onLogConsumption={(p) => runAction(() => api.logConsumption(p), 'Dispensing logged & FEFO deducted.')}
            busy={busy}
          />
        )}

        {activeTab === 'predictions' && <PredictionsView data={data} onNavigate={setActiveTab} />}

        {activeTab === 'redistribution' && (
          <RedistributionView
            data={data}
            onApprove={(id, actor, notes) =>
              runAction(() => api.approveTransfer(id, actor, notes), 'Transfer authorized & dispatched!')
            }
            onComplete={(id) => runAction(() => api.completeTransfer(id), 'Transfer delivered and checked into inventory!')}
            onReject={(id, actor, notes) =>
              runAction(() => api.rejectTransfer(id, actor, notes), 'Transfer proposal declined.')
            }
            onUpdateDashboard={(next) => {
              setData(next);
              showToast('Custom transfer dispatched!');
            }}
            busy={busy}
          />
        )}

        {activeTab === 'procurement' && (
          <ProcurementView
            data={data}
            onPlaceOrder={(medId, facId, qty, actor) =>
              runAction(
                () =>
                  api.placeOrder({
                    medicine_id: medId,
                    target_facility_id: facId,
                    quantity: qty,
                    approved_by: actor,
                  }),
                'Purchase Order placed and factored into forecast!'
              )
            }
            onReceiveOrder={(poId) => runAction(() => api.receiveOrder(poId), 'Shipment received into inventory!')}
            busy={busy}
          />
        )}

        {activeTab === 'reports' && <ReportsView data={data} />}

        {activeTab === 'settings' && (
          <SettingsView
            data={data}
            aiStatus={aiStatus}
            onConfigureAI={async (apiKey, model, adminToken) => {
              try {
                const status = await api.configureAI(apiKey, model, adminToken);
                setAiStatus(status);
                if (status.connected) {
                  setError(null);
                  showToast(`Live AI connected (${status.model})!`);
                } else {
                  setError(status.message);
                }
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Failed to configure AI');
              }
            }}
            onRefreshAIStatus={async () => {
              const status = await api.getAIStatus();
              setAiStatus(status);
            }}
            onUpdateSettings={(s: EngineSettings) =>
              runAction(() => api.updateSettings(s), 'AI parameters updated and forecasts recalculated.')
            }
            onApplyScenario={(s) => runAction(() => api.applyScenario(s), `Applied scenario: ${s}`)}
            onReset={() => runAction(() => api.resetBaseline(), 'Restored default Challenge Baseline.')}
            busy={busy}
          />
        )}
      </main>

      <DecisionModal
        recommendation={activeDecision}
        dashboard={data}
        onClose={() => setActiveDecision(null)}
        onApproveTransfer={(id, actor) =>
          runAction(() => api.approveTransfer(id, actor), 'Transfer authorized & dispatched!')
        }
        onPlaceOrder={(medId, facId, qty, actor) =>
          runAction(
            () =>
              api.placeOrder({
                medicine_id: medId,
                target_facility_id: facId,
                quantity: qty,
                approved_by: actor,
              }),
            'Purchase order placed!'
          )
        }
        busy={busy}
      />

      <CopilotDrawer open={copilotOpen} aiStatus={aiStatus} onClose={() => setCopilotOpen(false)} onNavigate={setActiveTab} />
    </div>
  );
}

export default App;
