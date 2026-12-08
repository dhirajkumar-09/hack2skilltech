import React, { useEffect, useMemo, useState } from 'react';
import { TrendingUp, Clock, AlertTriangle, ArrowRight } from 'lucide-react';
import { api } from '../api/client';
import type { DashboardPayload, NavTab, PredictionDetailPayload } from '../types/supply';

interface PredictionsViewProps {
  data: DashboardPayload;
  onNavigate: (tab: NavTab) => void;
}

export const PredictionsView: React.FC<PredictionsViewProps> = ({ data, onNavigate }) => {
  const [facId, setFacId] = useState('FAC-A');
  const [medId, setMedId] = useState('MED-X');
  const [detail, setDetail] = useState<PredictionDetailPayload | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getPredictionDetail(facId, medId)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [facId, medId, data]);

  // Flatten all facility-medicine cells ranked by lowest days_until_stockout
  const stockoutRanking = useMemo(() => {
    const items: {
      facId: string;
      facCode: string;
      medId: string;
      medName: string;
      generic: string;
      stock: number;
      burn: number;
      trend: number;
      dos: number;
      risk: string;
    }[] = [];
    for (const row of data.inventory_matrix) {
      for (const fac of data.facilities) {
        const c = row.facilities[fac.id];
        items.push({
          facId: fac.id,
          facCode: fac.code,
          medId: row.id,
          medName: row.display_name,
          generic: row.generic_name,
          stock: c.stock,
          burn: c.avg_daily_demand,
          trend: c.trend_pct_7d,
          dos: c.days_until_stockout,
          risk: c.risk_level,
        });
      }
    }
    return items.sort((a, b) => a.dos - b.dos).slice(0, 12);
  }, [data]);

  const maxHist = useMemo(() => {
    if (!detail) return 5;
    return Math.max(1, ...detail.historical_30d);
  }, [detail]);

  const maxTraj = useMemo(() => {
    if (!detail) return 50;
    return Math.max(
      10,
      ...detail.trajectory_with_action.map((p) => p.upper_bound),
      ...detail.trajectory_without_action.map((p) => p.projected_stock)
    );
  }, [detail]);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-white">
          Predictive Stockout & Medicine Expiry Intelligence
        </h2>
        <p className="text-xs text-slate-400 mt-0.5">
          EWMA demand forecasting, 7-day trend momentum, confidence intervals, and batch-level FEFO expiry waste prediction.
        </p>
      </div>

      {/* Interactive Cell Deep-Dive Selector + Chart */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-7 glass-panel rounded-2xl p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-bold text-white">14-Day Depletion Trajectory & Confidence Band</h3>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <select
                aria-label="Select facility for prediction chart"
                value={facId}
                onChange={(e) => setFacId(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-white"
              >
                {data.facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.code}
                  </option>
                ))}
              </select>
              <select
                aria-label="Select medicine for prediction chart"
                value={medId}
                onChange={(e) => setMedId(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-white"
              >
                {data.medicines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {detail && (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-2.5">
                  <div className="text-[10px] text-slate-400">Usable Stock</div>
                  <div className="text-base font-bold font-mono-num text-white">{detail.current_stock}</div>
                </div>
                <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-2.5">
                  <div className="text-[10px] text-slate-400">EWMA Daily Demand</div>
                  <div className="text-base font-bold font-mono-num text-sky-300">
                    {detail.ewma_daily}/d{' '}
                    <span className="text-[10px] text-slate-400">({detail.trend_pct_7d >= 0 ? '+' : ''}{detail.trend_pct_7d}%)</span>
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-2.5">
                  <div className="text-[10px] text-slate-400">Predicted Stockout</div>
                  <div
                    className={`text-base font-bold font-mono-num ${
                      detail.days_until_stockout <= 4
                        ? 'text-rose-400'
                        : detail.days_until_stockout <= 7
                          ? 'text-amber-300'
                          : 'text-emerald-300'
                    }`}
                  >
                    {detail.days_until_stockout.toFixed(1)} days
                  </div>
                </div>
                <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-2.5">
                  <div className="text-[10px] text-slate-400">Safety Stock / ROP</div>
                  <div className="text-base font-bold font-mono-num text-indigo-300">
                    {detail.safety_stock} / {detail.reorder_point}
                  </div>
                </div>
              </div>

              {/* SVG Forecast with Confidence Band */}
              <svg viewBox="0 0 540 190" className="w-full h-auto">
                {(() => {
                  const w = 540;
                  const h = 190;
                  const pL = 38;
                  const pR = 16;
                  const pT = 16;
                  const pB = 28;
                  const x = (d: number) => pL + (d / 14) * (w - pL - pR);
                  const y = (v: number) => pT + (h - pT - pB) - (v / maxTraj) * (h - pT - pB);

                  const pts = detail.trajectory_with_action;
                  const noPts = detail.trajectory_without_action;
                  const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${x(p.day)} ${y(p.projected_stock)}`).join(' ');
                  const noLinePath = noPts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${x(p.day)} ${y(p.projected_stock)}`).join(' ');
                  const bandPath =
                    pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${x(p.day)} ${y(p.upper_bound)}`).join(' ') +
                    ' ' +
                    [...pts]
                      .reverse()
                      .map((p) => `L ${x(p.day)} ${y(p.lower_bound)}`)
                      .join(' ') +
                    ' Z';

                  return (
                    <>
                      {[0, 0.5, 1].map((r) => {
                        const val = Math.round(maxTraj * r);
                        return (
                          <g key={r}>
                            <line x1={pL} y1={y(val)} x2={w - pR} y2={y(val)} stroke="rgba(148,163,184,0.12)" strokeDasharray="3 4" />
                            <text x={pL - 6} y={y(val) + 3} textAnchor="end" className="fill-slate-400 text-[9.5px] font-mono-num">
                              {val}
                            </text>
                          </g>
                        );
                      })}
                      {/* Safety Stock Horizon Line */}
                      {detail.safety_stock <= maxTraj && (
                        <>
                          <line
                            x1={pL}
                            y1={y(detail.safety_stock)}
                            x2={w - pR}
                            y2={y(detail.safety_stock)}
                            stroke="#fbbf24"
                            strokeOpacity={0.5}
                            strokeDasharray="5 4"
                          />
                          <text x={w - pR} y={y(detail.safety_stock) - 4} textAnchor="end" className="fill-amber-300 text-[9px]">
                            Safety Buffer ({detail.safety_stock})
                          </text>
                        </>
                      )}
                      <path d={bandPath} fill="rgba(56,189,248,0.15)" />
                      <path d={noLinePath} fill="none" stroke="#fb7185" strokeWidth={1.6} strokeDasharray="4 4" />
                      <path d={linePath} fill="none" stroke="#38bdf8" strokeWidth={2.5} />
                      {[0, 3, 7, 10, 14].map((d) => (
                        <text key={d} x={x(d)} y={h - 8} textAnchor="middle" className="fill-slate-400 text-[9.5px]">
                          Day {d}
                        </text>
                      ))}
                    </>
                  );
                })()}
              </svg>

              {/* 30-Day Historical Consumption Bar Strip */}
              <div>
                <div className="flex justify-between text-[11px] text-slate-400 mb-1.5">
                  <span>Historical 30-Day Daily Consumption</span>
                  <span className="font-mono-num">
                    7d Avg: {detail.avg_7d}/d vs 21d Avg: {detail.avg_21d}/d
                  </span>
                </div>
                <div className="flex items-end gap-1 h-12 bg-slate-950/60 rounded-xl p-2 border border-slate-800/80">
                  {detail.historical_30d.map((val, idx) => (
                    <div
                      key={idx}
                      title={`Day -${29 - idx}: ${val} units`}
                      style={{ height: `${Math.max(12, Math.round((val / maxHist) * 100))}%` }}
                      className={`flex-1 rounded-t-sm ${
                        idx >= 23 ? 'bg-sky-400' : 'bg-slate-600/75'
                      }`}
                    />
                  ))}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Highest Risk Rankings */}
        <div className="xl:col-span-5 glass-panel rounded-2xl p-4 flex flex-col">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle className="w-4 h-4 text-rose-400" />
            <h3 className="text-sm font-bold text-white">Priority Stockout Watchlist</h3>
          </div>
          <div className="space-y-2 overflow-y-auto max-h-[370px] pr-1">
            {stockoutRanking.map((item) => {
              const selected = item.facId === facId && item.medId === medId;
              const badgeCls =
                item.risk === 'critical'
                  ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
                  : item.risk === 'high'
                    ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
                    : 'bg-slate-800 text-slate-300 border-slate-700';
              return (
                <button
                  key={`${item.facId}-${item.medId}`}
                  onClick={() => {
                    setFacId(item.facId);
                    setMedId(item.medId);
                  }}
                  className={`w-full text-left rounded-xl p-2.5 border transition flex items-center justify-between gap-3 cursor-pointer ${
                    selected
                      ? 'bg-sky-500/15 border-sky-400/50'
                      : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white truncate">
                      {item.medName} · <span className="text-sky-300">{item.facCode}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono-num">
                      {item.stock}u stock · {item.burn}/d ({item.trend >= 0 ? '+' : ''}
                      {item.trend}%)
                    </div>
                  </div>
                  <span className={`px-2.5 py-1 rounded-lg border text-xs font-bold font-mono-num shrink-0 ${badgeCls}`}>
                    {item.dos.toFixed(1)}d left
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Batch-Level Medicine Expiry Intelligence Table */}
      <div className="glass-panel rounded-2xl p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-amber-400" />
            <div>
              <h3 className="text-sm font-bold text-white">FEFO Batch Expiry Intelligence & Wastage Forecast</h3>
              <p className="text-[11px] text-slate-400">
                Identifies lots where batch quantity exceeds projected local consumption before expiry date.
              </p>
            </div>
          </div>
          <button
            onClick={() => onNavigate('redistribution')}
            className="text-xs font-semibold text-emerald-300 hover:text-emerald-200 flex items-center gap-1 cursor-pointer"
          >
            Resolve via Smart Redistribution <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <caption className="sr-only">
              FEFO Batch Expiry Intelligence and Wastage Forecast across regional healthcare facilities
            </caption>
            <thead>
              <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                <th scope="col" className="py-2.5 pr-3">Batch / Facility</th>
                <th scope="col" className="py-2.5 px-3">Medicine</th>
                <th scope="col" className="py-2.5 px-3 text-right">Batch Qty</th>
                <th scope="col" className="py-2.5 px-3 text-right">Expires In</th>
                <th scope="col" className="py-2.5 px-3 text-right">Burn Rate</th>
                <th scope="col" className="py-2.5 px-3 text-right">Unconsumed Waste Risk</th>
                <th scope="col" className="py-2.5 pl-3">AI Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {data.expiry_alerts.map((exp) => (
                <tr key={exp.batch_id} className="hover:bg-slate-900/40">
                  <td className="py-2.5 pr-3">
                    <div className="font-mono-num font-bold text-white">{exp.lot_number}</div>
                    <div className="text-[11px] text-slate-400">{exp.facility_code}</div>
                  </td>
                  <td className="py-2.5 px-3">
                    <div className="font-semibold text-slate-200">{exp.medicine_name}</div>
                    <div className="text-[10.5px] text-slate-500">{exp.generic_name}</div>
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono-num text-white">{exp.quantity}</td>
                  <td className="py-2.5 px-3 text-right font-mono-num font-bold text-amber-300">
                    {exp.days_until_expiry}d
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono-num text-slate-300">
                    {exp.facility_daily_burn}/d
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono-num">
                    {exp.projected_waste_units > 0 ? (
                      <span className="px-2 py-0.5 rounded-md bg-rose-500/20 text-rose-300 border border-rose-500/35 font-bold">
                        {exp.projected_waste_units.toFixed(0)}u (${exp.waste_value.toFixed(0)})
                      </span>
                    ) : (
                      <span className="text-emerald-300">0u (Consumed)</span>
                    )}
                  </td>
                  <td className="py-2.5 pl-3 text-slate-200">{exp.recommended_action}</td>
                </tr>
              ))}
              {data.expiry_alerts.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-slate-400">
                    No expiring batches detected within the current warning horizon.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
