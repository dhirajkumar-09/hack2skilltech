import React, { useState } from 'react';
import { Sliders, Flame, Truck, Clock, RotateCcw, Snowflake } from 'lucide-react';
import type { DashboardPayload, EngineSettings } from '../types/supply';

interface SettingsViewProps {
  data: DashboardPayload;
  onUpdateSettings: (s: EngineSettings) => Promise<void>;
  onApplyScenario: (scenario: 'baseline' | 'flu_surge' | 'supplier_disruption' | 'expiry_crisis') => Promise<void>;
  onReset: () => Promise<void>;
  busy: boolean;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  data,
  onUpdateSettings,
  onApplyScenario,
  onReset,
  busy,
}) => {
  const [draft, setDraft] = useState<EngineSettings>(data.settings);

  const scenarios: {
    id: 'baseline' | 'flu_surge' | 'supplier_disruption' | 'expiry_crisis';
    title: string;
    desc: string;
    icon: React.ReactNode;
  }[] = [
    {
      id: 'baseline',
      title: 'Challenge Baseline (A/B/C Network)',
      desc: 'Restores the exact Medicine X, Y, Z scenario (5/100/20, 80/10/15, 20/15/120) and 24-SKU baseline.',
      icon: <RotateCcw className="w-4 h-4 text-sky-400" />,
    },
    {
      id: 'flu_surge',
      title: 'Seasonal Respiratory Surge (+45% Demand)',
      desc: 'Simulates sudden regional clinical spike increasing daily burn across antibiotics and emergency supplies.',
      icon: <Flame className="w-4 h-4 text-rose-400" />,
    },
    {
      id: 'supplier_disruption',
      title: 'Supplier Lead-Time Disruption (2x Lead Time)',
      desc: 'Doubles vendor replenishment windows to stress-test safety buffers and inter-facility transfers.',
      icon: <Truck className="w-4 h-4 text-amber-400" />,
    },
    {
      id: 'expiry_crisis',
      title: 'Shelf-Life Compression Stress Test',
      desc: 'Shortens expiration horizons on high-volume lots to evaluate FEFO expiry rescue capacity.',
      icon: <Clock className="w-4 h-4 text-emerald-400" />,
    },
  ];

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-white">AI Engine Calibration & Scenario Lab</h2>
        <p className="text-xs text-slate-400 mt-0.5">
          Tune forecasting smoothing, safety stock service levels, and run live stress-test scenarios.
        </p>
      </div>

      {/* Scenario Presets */}
      <div className="glass-panel rounded-2xl p-4 md:p-5 space-y-3">
        <h3 className="text-sm font-bold text-white">Supply-Chain Simulation Presets</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {scenarios.map((sc) => {
            const active = data.settings.active_scenario === sc.id;
            return (
              <button
                key={sc.id}
                disabled={busy}
                onClick={() => onApplyScenario(sc.id)}
                className={`text-left rounded-xl p-3.5 border transition cursor-pointer flex items-start gap-3 ${
                  active
                    ? 'bg-sky-500/15 border-sky-400/50'
                    : 'bg-slate-900/65 border-slate-800 hover:border-slate-600'
                }`}
              >
                <div className="w-9 h-9 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-center shrink-0">
                  {sc.icon}
                </div>
                <div>
                  <div className="text-xs font-bold text-white">{sc.title}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{sc.desc}</div>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Parameter Sliders */}
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await onUpdateSettings(draft);
        }}
        className="glass-panel rounded-2xl p-4 md:p-5 space-y-4"
      >
        <div className="flex items-center gap-2">
          <Sliders className="w-4 h-4 text-sky-400" />
          <h3 className="text-sm font-bold text-white">Predictive & Optimization Parameters</h3>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
            <div className="flex justify-between mb-1">
              <label htmlFor="setting-ewma" className="text-slate-300">
                EWMA Smoothing (α)
              </label>
              <span className="font-mono-num font-bold text-sky-300">{draft.ewma_alpha}</span>
            </div>
            <input
              id="setting-ewma"
              type="range"
              min={0.1}
              max={0.7}
              step={0.02}
              value={draft.ewma_alpha}
              onChange={(e) => setDraft({ ...draft, ewma_alpha: Number(e.target.value) })}
              className="w-full accent-sky-400"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
            <div className="flex justify-between mb-1">
              <label htmlFor="setting-zscore" className="text-slate-300">
                Service Level Z-Score
              </label>
              <span className="font-mono-num font-bold text-sky-300">{draft.service_level_z}</span>
            </div>
            <input
              id="setting-zscore"
              type="range"
              min={1.0}
              max={2.5}
              step={0.05}
              value={draft.service_level_z}
              onChange={(e) => setDraft({ ...draft, service_level_z: Number(e.target.value) })}
              className="w-full accent-sky-400"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
            <div className="flex justify-between mb-1">
              <label htmlFor="setting-stockout-window" className="text-slate-300">
                Stockout Alert Window (days)
              </label>
              <span className="font-mono-num font-bold text-rose-300">{draft.stockout_high_days}d</span>
            </div>
            <input
              id="setting-stockout-window"
              type="range"
              min={3}
              max={14}
              step={1}
              value={draft.stockout_high_days}
              onChange={(e) => setDraft({ ...draft, stockout_high_days: Number(e.target.value) })}
              className="w-full accent-rose-400"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
            <div className="flex justify-between mb-1">
              <label htmlFor="setting-expiry-window" className="text-slate-300">
                Expiry Warning Horizon
              </label>
              <span className="font-mono-num font-bold text-amber-300">{draft.expiry_warning_days}d</span>
            </div>
            <input
              id="setting-expiry-window"
              type="range"
              min={10}
              max={60}
              step={5}
              value={draft.expiry_warning_days}
              onChange={(e) => setDraft({ ...draft, expiry_warning_days: Number(e.target.value) })}
              className="w-full accent-amber-400"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
            <div className="flex justify-between mb-1">
              <label htmlFor="setting-demand-mult" className="text-slate-300">
                Demand Multiplier
              </label>
              <span className="font-mono-num font-bold text-emerald-300">{draft.demand_multiplier.toFixed(2)}x</span>
            </div>
            <input
              id="setting-demand-mult"
              type="range"
              min={0.6}
              max={2.0}
              step={0.05}
              value={draft.demand_multiplier}
              onChange={(e) => setDraft({ ...draft, demand_multiplier: Number(e.target.value) })}
              className="w-full accent-emerald-400"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3 flex items-center justify-between">
            <label htmlFor="setting-cold-chain" className="flex items-center gap-2 text-slate-200 font-medium cursor-pointer">
              <Snowflake className="w-4 h-4 text-sky-400" aria-hidden="true" />
              <span>Strict Cold-Chain Routing</span>
            </label>
            <input
              id="setting-cold-chain"
              type="checkbox"
              checked={draft.enforce_cold_chain}
              onChange={(e) => setDraft({ ...draft, enforce_cold_chain: e.target.checked })}
              className="w-4 h-4 accent-sky-400 cursor-pointer"
            />
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            disabled={busy}
            onClick={onReset}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 font-semibold cursor-pointer"
          >
            Restore Defaults
          </button>
          <button
            type="submit"
            disabled={busy}
            className="px-5 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs cursor-pointer"
          >
            Apply Parameters & Re-Run AI
          </button>
        </div>
      </form>
    </div>
  );
};
