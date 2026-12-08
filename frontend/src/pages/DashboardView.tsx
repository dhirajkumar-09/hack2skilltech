import React, { useState } from 'react';
import {
  Pill,
  AlertTriangle,
  Clock,
  ArrowLeftRight,
  Sparkles,
  Flame,
  RotateCcw,
  ShieldAlert,
  ShoppingCart,
  ChevronRight,
  Activity,
} from 'lucide-react';
import type { AIRecommendation, DashboardPayload, NavTab } from '../types/supply';
import { ForecastChart } from '../components/ForecastChart';
import { NetworkMap } from '../components/NetworkMap';

interface DashboardViewProps {
  data: DashboardPayload;
  onNavigate: (tab: NavTab) => void;
  onInspectDecision: (rec: AIRecommendation) => void;
  onApplyScenario: (scenario: 'baseline' | 'flu_surge' | 'supplier_disruption' | 'expiry_crisis') => Promise<void>;
  onReset: () => Promise<void>;
  busy: boolean;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  data,
  onNavigate,
  onInspectDecision,
  onApplyScenario,
  onReset,
  busy,
}) => {
  const [selectedMedId, setSelectedMedId] = useState<string>('MED-X');
  const { kpis } = data;
  const spotlightRows = data.inventory_matrix.filter((r) => r.is_spotlight);

  const cardTheme = (rec: AIRecommendation) => {
    if (rec.kind === 'stockout') {
      return {
        wrapper: 'bg-gradient-to-r from-rose-950/65 to-rose-900/20 border-rose-500/40 hover:border-rose-400/70',
        iconBg: 'bg-rose-500/20 text-rose-300 border-rose-400/40',
        btn: 'bg-rose-500 hover:bg-rose-400 text-white',
        icon: <AlertTriangle className="w-4 h-4" />,
      };
    }
    if (rec.kind === 'redistribution') {
      return {
        wrapper: 'bg-gradient-to-r from-emerald-950/65 to-emerald-900/20 border-emerald-500/40 hover:border-emerald-400/70',
        iconBg: 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40',
        btn: 'bg-emerald-500 hover:bg-emerald-400 text-slate-950',
        icon: <ArrowLeftRight className="w-4 h-4" />,
      };
    }
    if (rec.kind === 'procurement') {
      return {
        wrapper: 'bg-gradient-to-r from-indigo-950/65 to-indigo-900/20 border-indigo-500/40 hover:border-indigo-400/70',
        iconBg: 'bg-indigo-500/20 text-indigo-300 border-indigo-400/40',
        btn: 'bg-indigo-500 hover:bg-indigo-400 text-white',
        icon: <ShoppingCart className="w-4 h-4" />,
      };
    }
    return {
      wrapper: 'bg-gradient-to-r from-amber-950/60 to-amber-900/20 border-amber-500/35 hover:border-amber-400/65',
      iconBg: 'bg-amber-500/20 text-amber-300 border-amber-400/40',
      btn: 'bg-amber-500 hover:bg-amber-400 text-slate-950',
      icon: <Clock className="w-4 h-4" />,
    };
  };

  return (
    <div className="space-y-5">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-sky-400/20 bg-gradient-to-r from-[#091832] via-[#0b2144] to-[#08152b] p-5 md:p-6 shadow-2xl">
        {/* Subtle decorative molecular radial glow */}
        <div
          className="pointer-events-none absolute -right-16 -top-16 w-80 h-80 rounded-full opacity-35"
          style={{ background: 'radial-gradient(circle, rgba(56,189,248,0.45), transparent 70%)' }}
        />
        <div className="relative flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="max-w-2xl">
            <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight text-white">
              The Last-Mile <span className="text-sky-400">Healthcare Crisis</span>
            </h1>
            <p className="text-sm md:text-base font-semibold text-sky-200/95 mt-0.5">
              Preventing Essential Medicine Stockouts Before They Happen
            </p>
            <p className="text-xs md:text-sm text-slate-300/85 mt-1.5 leading-relaxed">
              An AI-powered platform to predict shortages, identify expiring surplus, and intelligently
              redistribute essential medicine across regional healthcare facilities.
            </p>
          </div>

          <div className="flex flex-col items-start lg:items-end gap-2.5 shrink-0">
            <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-950/65 border border-sky-400/35 shadow-lg">
              <div className="px-2 py-0.5 rounded-md bg-sky-500/20 border border-sky-400/40 text-sky-300 text-[11px] font-bold font-mono-num">
                AI
              </div>
              <div className="text-left">
                <div className="text-xs font-bold text-white leading-none">AI-Powered</div>
                <div className="text-[11px] text-sky-300/85 mt-0.5">Supply Chain Intelligence</div>
              </div>
            </div>

            {/* Interactive Simulation Quick Controls */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={() => onApplyScenario('flu_surge')}
                disabled={busy}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer disabled:opacity-50 ${
                  data.settings.active_scenario === 'flu_surge'
                    ? 'bg-amber-500/25 border-amber-400/60 text-amber-200'
                    : 'bg-slate-900/70 hover:bg-slate-800 border-slate-700 text-slate-300'
                }`}
              >
                <Flame className="w-3.5 h-3.5 text-amber-400" />
                Outbreak Surge (+45%)
              </button>
              <button
                onClick={onReset}
                disabled={busy}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-900/70 hover:bg-slate-800 border border-slate-700 text-slate-300 transition cursor-pointer disabled:opacity-50"
              >
                <RotateCcw className="w-3.5 h-3.5 text-sky-400" />
                Reset Baseline
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* 4 KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <button
          type="button"
          onClick={() => onNavigate('inventory')}
          className="glass-panel glass-panel-hover border-t-2 border-t-sky-400/60 rounded-2xl p-4 text-left flex items-center gap-4 cursor-pointer"
        >
          <div className="w-12 h-12 rounded-2xl bg-sky-500/15 border border-sky-400/35 flex items-center justify-center text-sky-400 shrink-0 shadow-[0_0_20px_rgba(56,189,248,0.2)]">
            <Pill className="w-6 h-6" aria-hidden="true" />
          </div>
          <div>
            <div className="text-xs text-slate-300 font-medium">Total Medicines Tracked</div>
            <div className="flex items-baseline gap-2 mt-0.5">
              <span className="text-2xl font-extrabold text-white font-mono-num">
                {kpis.total_medicines_tracked}
              </span>
              <span className="text-xs font-semibold text-emerald-400 font-mono-num">
                {kpis.total_units_network.toLocaleString()} units
              </span>
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('predictions')}
          className="glass-panel glass-panel-hover border-t-2 border-t-rose-400/60 rounded-2xl p-4 text-left flex items-center gap-4 cursor-pointer"
        >
          <div className="w-12 h-12 rounded-2xl bg-rose-500/15 border border-rose-400/35 flex items-center justify-center text-rose-400 shrink-0 shadow-[0_0_20px_rgba(244,63,94,0.2)]">
            <AlertTriangle className="w-6 h-6" aria-hidden="true" />
          </div>
          <div>
            <div className="text-xs text-slate-300 font-medium">
              At Risk of Stockout <span className="text-slate-400">(within {data.settings.stockout_high_days}d)</span>
            </div>
            <div className="flex items-baseline gap-2 mt-0.5">
              <span className="text-2xl font-extrabold text-white font-mono-num">
                {kpis.at_risk_stockout_count}
              </span>
              <span className="text-xs font-semibold text-rose-400 font-mono-num">
                {kpis.at_risk_facility_alerts} facility alerts
              </span>
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('predictions')}
          className="glass-panel glass-panel-hover border-t-2 border-t-amber-400/60 rounded-2xl p-4 text-left flex items-center gap-4 cursor-pointer"
        >
          <div className="w-12 h-12 rounded-2xl bg-amber-500/15 border border-amber-400/35 flex items-center justify-center text-amber-400 shrink-0 shadow-[0_0_20px_rgba(245,158,11,0.2)]">
            <Clock className="w-6 h-6" aria-hidden="true" />
          </div>
          <div>
            <div className="text-xs text-slate-300 font-medium">
              Expiring Soon <span className="text-slate-400">(within {data.settings.expiry_warning_days}d)</span>
            </div>
            <div className="flex items-baseline gap-2 mt-0.5">
              <span className="text-2xl font-extrabold text-white font-mono-num">
                {kpis.expiring_soon_count}
              </span>
              <span className="text-xs font-semibold text-amber-300 font-mono-num">
                {kpis.projected_waste_units.toFixed(0)}u waste risk
              </span>
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('redistribution')}
          className="glass-panel glass-panel-hover border-t-2 border-t-emerald-400/60 rounded-2xl p-4 text-left flex items-center gap-4 cursor-pointer"
        >
          <div className="w-12 h-12 rounded-2xl bg-emerald-500/15 border border-emerald-400/35 flex items-center justify-center text-emerald-400 shrink-0 shadow-[0_0_20px_rgba(16,185,129,0.2)]">
            <ArrowLeftRight className="w-6 h-6" aria-hidden="true" />
          </div>
          <div>
            <div className="text-xs text-slate-300 font-medium">Suggested Transfers</div>
            <div className="flex items-baseline gap-2 mt-0.5">
              <span className="text-2xl font-extrabold text-white font-mono-num">
                {kpis.suggested_transfers_count}
              </span>
              <span className="text-xs font-semibold text-emerald-400 font-mono-num">
                {kpis.suggested_transfer_units} units ready
              </span>
            </div>
          </div>
        </button>
      </div>

      {/* Main 3-Column Intelligence Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
        <div className="xl:col-span-5">
          <ForecastChart
            forecastSeries={data.forecast_series}
            selectedMedicineId={selectedMedId}
            onSelectMedicine={setSelectedMedId}
          />
        </div>

        <div className="xl:col-span-4">
          <NetworkMap
            facilities={data.facilities}
            routes={data.routes}
            transfers={data.transfers}
          />
        </div>

        {/* AI Recommendations Stack */}
        <div className="xl:col-span-3 glass-panel rounded-2xl p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center text-sky-300">
                  <Sparkles className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-white leading-tight">AI Recommendations</h3>
                  <p className="text-[11px] text-slate-400">Prioritized preventive actions</p>
                </div>
              </div>
            </div>

            <div className="space-y-2.5">
              {data.ai_recommendations.slice(0, 3).map((rec) => {
                const theme = cardTheme(rec);
                return (
                  <div
                    key={rec.id}
                    className={`rounded-xl border p-3 transition-all ${theme.wrapper}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5 min-w-0">
                        <div className={`w-7 h-7 rounded-lg border flex items-center justify-center shrink-0 mt-0.5 ${theme.iconBg}`}>
                          {theme.icon}
                        </div>
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-white leading-snug">{rec.title}</div>
                          <p className="text-[11px] text-slate-300 mt-0.5 leading-snug">{rec.subtitle}</p>
                          <div className="flex flex-wrap items-center gap-1.5 mt-1.5 text-[10px] font-mono-num">
                            {rec.impact_metrics.confidence && (
                              <span className="px-1.5 py-0.5 rounded bg-slate-950/60 text-sky-300 border border-sky-400/25">
                                {rec.impact_metrics.confidence}% conf
                              </span>
                            )}
                            {rec.impact_metrics.days_before !== undefined && rec.impact_metrics.days_after !== undefined && (
                              <span className="px-1.5 py-0.5 rounded bg-slate-950/60 text-emerald-300 border border-emerald-400/25">
                                {rec.impact_metrics.days_before}d → {rec.impact_metrics.days_after}d
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                      <button
                        onClick={() => onInspectDecision(rec)}
                        className={`shrink-0 px-2.5 py-1.5 rounded-lg text-[11px] font-bold transition cursor-pointer shadow-sm ${theme.btn}`}
                      >
                        {rec.action_label}
                      </button>
                    </div>
                  </div>
                );
              })}

              {data.ai_recommendations.length === 0 && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/30 p-4 text-xs text-emerald-200">
                  All 24 essential medicines across all 5 facilities have healthy coverage.
                </div>
              )}
            </div>
          </div>

          <button
            onClick={() => onNavigate('redistribution')}
            className="mt-3 w-full py-2 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-slate-700/80 text-xs font-semibold text-sky-300 flex items-center justify-center gap-1 transition cursor-pointer"
          >
            Open Full Action Center <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Realistic Example Live Network Matrix (Medicine X, Y, Z across Facilities A..E) */}
      <div className="glass-panel rounded-2xl p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-sky-400" />
            <h3 className="text-sm font-bold text-white">
              Live Cross-Facility Spotlight Matrix (Medicine X, Y, Z)
            </h3>
          </div>
          <button
            onClick={() => onNavigate('inventory')}
            className="text-xs text-sky-300 hover:text-sky-200 font-semibold flex items-center gap-1 cursor-pointer"
          >
            View All 24 Medicines <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">
              Live Cross-Facility Spotlight Stock and Coverage Matrix for Medicine X, Medicine Y, and Medicine Z
            </caption>
            <thead>
              <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                <th scope="col" className="py-2.5 pr-4 font-semibold">Essential Medicine</th>
                {data.facilities.map((fac) => (
                  <th key={fac.id} scope="col" className="py-2.5 px-3 font-semibold text-center">
                    <div>{fac.code}</div>
                    <div className="text-[10px] font-normal text-slate-400 truncate max-w-[130px] mx-auto">
                      {fac.name}
                    </div>
                  </th>
                ))}
                <th scope="col" className="py-2.5 pl-3 font-semibold text-right">Network Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {spotlightRows.map((row) => (
                <tr key={row.id} className="hover:bg-slate-900/40 transition">
                  <td className="py-3 pr-4">
                    <div className="font-bold text-white flex items-center gap-1.5">
                      <span>{row.display_name}</span>
                      {row.cold_chain_required && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-400/25">
                          2-8°C
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-400">{row.generic_name}</div>
                  </td>
                  {data.facilities.map((fac) => {
                    const cell = row.facilities[fac.id];
                    const pillCls =
                      cell.risk_level === 'critical'
                        ? 'bg-rose-500/15 border-rose-400/45 text-rose-200'
                        : cell.risk_level === 'high'
                          ? 'bg-amber-500/15 border-amber-400/40 text-amber-200'
                          : cell.projected_waste_units > 4
                            ? 'bg-emerald-500/15 border-amber-400/45 text-emerald-200'
                            : 'bg-slate-900/70 border-slate-800 text-slate-200';
                    return (
                      <td key={fac.id} className="py-2.5 px-2 text-center">
                        <div className={`inline-flex flex-col items-center px-3 py-1.5 rounded-xl border min-w-[92px] ${pillCls}`}>
                          <span className="font-bold font-mono-num text-sm">
                            {cell.stock} <span className="text-[10px] font-normal opacity-80">{row.unit_label}</span>
                          </span>
                          <span className="text-[10px] font-mono-num opacity-90 flex items-center gap-1">
                            {cell.days_until_stockout <= 7 && <ShieldAlert className="w-3 h-3 text-rose-400" />}
                            {cell.days_until_stockout.toFixed(1)}d supply
                          </span>
                          {cell.projected_waste_units > 2 && (
                            <span className="text-[9.5px] text-amber-300 font-semibold mt-0.5">
                              {cell.projected_waste_units.toFixed(0)}u exp risk
                            </span>
                          )}
                        </div>
                      </td>
                    );
                  })}
                  <td className="py-3 pl-3 text-right font-mono-num font-bold text-white">
                    {row.total_network_stock} <span className="text-[11px] font-normal text-slate-400">{row.unit_label}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
