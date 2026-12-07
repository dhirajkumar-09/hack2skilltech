import React from 'react';
import { Download, ShieldCheck, DollarSign, Leaf, History } from 'lucide-react';
import { api } from '../api/client';
import type { DashboardPayload } from '../types/supply';

interface ReportsViewProps {
  data: DashboardPayload;
}

export const ReportsView: React.FC<ReportsViewProps> = ({ data }) => {
  const downloadJson = async () => {
    const report = await api.exportReport();
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `medsupply-intelligence-day-${data.current_day}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const sanitizeCsvCell = (raw: string) => {
    // Prevent spreadsheet formula injection (=, +, -, @, tab, CR)
    const safe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
    return `"${safe.replace(/"/g, '""')}"`;
  };

  const downloadCsv = () => {
    const header = ['Medicine', 'Generic', 'Facility', 'Stock', 'DailyBurn', 'DaysUntilStockout', 'RiskLevel', 'ProjectedWaste'];
    const rows: string[][] = [];
    for (const row of data.inventory_matrix) {
      for (const fac of data.facilities) {
        const c = row.facilities[fac.id];
        rows.push([
          row.display_name,
          row.generic_name,
          fac.code,
          String(c.stock),
          String(c.avg_daily_demand),
          String(c.days_until_stockout),
          c.risk_level,
          String(c.projected_waste_units),
        ]);
      }
    }
    const csv = [header, ...rows].map((r) => r.map(sanitizeCsvCell).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `medsupply-inventory-risk-day-${data.current_day}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-white">Executive Impact Reports & Audit Trail</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Track prevented stockouts, rescued expiring inventory, cost avoidance, and verifiable authorization records.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={downloadCsv}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white text-xs font-semibold cursor-pointer"
          >
            <Download className="w-4 h-4 text-sky-400" /> Export Risk CSV
          </button>
          <button
            onClick={downloadJson}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold cursor-pointer"
          >
            <Download className="w-4 h-4" /> Export Full JSON Report
          </button>
        </div>
      </div>

      {/* Cumulative Impact Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="glass-panel rounded-2xl p-4 flex items-center gap-4">
          <div className="w-11 h-11 rounded-xl bg-emerald-500/15 border border-emerald-400/35 flex items-center justify-center text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs text-slate-400">Stockouts Prevented</div>
            <div className="text-2xl font-extrabold font-mono-num text-white">
              {data.kpis.cumulative_stockouts_prevented}
            </div>
            <div className="text-[11px] text-emerald-300">Via proactive inter-facility transfers</div>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-4 flex items-center gap-4">
          <div className="w-11 h-11 rounded-xl bg-amber-500/15 border border-amber-400/35 flex items-center justify-center text-amber-400">
            <Leaf className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs text-slate-400">Expiring Units Rescued</div>
            <div className="text-2xl font-extrabold font-mono-num text-white">
              {data.kpis.cumulative_expiry_units_saved}
            </div>
            <div className="text-[11px] text-amber-300">
              {data.kpis.projected_waste_units.toFixed(0)}u still flagged for rescue
            </div>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-4 flex items-center gap-4">
          <div className="w-11 h-11 rounded-xl bg-sky-500/15 border border-sky-400/35 flex items-center justify-center text-sky-400">
            <DollarSign className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs text-slate-400">Supply Cost & Waste Saved</div>
            <div className="text-2xl font-extrabold font-mono-num text-white">
              ${data.kpis.cumulative_cost_savings.toLocaleString(undefined, { maximumFractionDigits: 0 })}
            </div>
            <div className="text-[11px] text-sky-300">Avoided emergency orders + spoilage</div>
          </div>
        </div>
      </div>

      {/* Audit Log */}
      <div className="glass-panel rounded-2xl p-4 md:p-5">
        <div className="flex items-center gap-2 mb-3">
          <History className="w-4 h-4 text-sky-400" />
          <h3 className="text-sm font-bold text-white">Authorized Operations & Telemetry Audit Log</h3>
        </div>
        <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
          {data.audit_log.map((entry) => (
            <div
              key={entry.id}
              className="rounded-xl bg-slate-900/70 border border-slate-800 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono-num text-[11px] px-2 py-0.5 rounded bg-sky-500/15 text-sky-300">
                    {entry.timestamp}
                  </span>
                  <span className="font-bold text-white">{entry.summary}</span>
                </div>
                <p className="text-[11px] text-slate-400 mt-1">{entry.details}</p>
              </div>
              <div className="text-right shrink-0">
                <div className="text-[11px] font-semibold text-slate-300">{entry.actor}</div>
                {entry.impact_value != null && (
                  <div className="text-[11px] font-mono-num text-emerald-300">
                    Value: ${entry.impact_value.toLocaleString()}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
