import React, { useMemo, useState } from 'react';
import { TrendingDown, Info } from 'lucide-react';
import type { MedicineForecast } from '../types/supply';

interface ForecastChartProps {
  forecastSeries: Record<string, MedicineForecast>;
  selectedMedicineId?: string;
  onSelectMedicine?: (medId: string) => void;
}

const SPOTLIGHT_META = [
  { id: 'MED-X', label: 'Medicine X', color: '#fb7185', glow: 'rgba(251, 113, 133, 0.45)' },
  { id: 'MED-Y', label: 'Medicine Y', color: '#38bdf8', glow: 'rgba(56, 189, 248, 0.4)' },
  { id: 'MED-Z', label: 'Medicine Z', color: '#818cf8', glow: 'rgba(129, 140, 248, 0.4)' },
];

export const ForecastChart: React.FC<ForecastChartProps> = ({
  forecastSeries,
  selectedMedicineId,
  onSelectMedicine,
}) => {
  const [hoverDay, setHoverDay] = useState<number | null>(null);
  const [unitMode, setUnitMode] = useState<'units' | 'normalized'>('units');

  const lines = useMemo(() => {
    return SPOTLIGHT_META.map((meta) => {
      const series = forecastSeries[meta.id];
      if (!series) return null;
      const pts = series.trajectory_with_action.slice(0, 15);
      const base = Math.max(1, pts[0]?.projected_stock ?? 1);
      return {
        ...meta,
        series,
        values: pts.map((p) => ({
          day: p.day,
          raw: p.projected_stock,
          pct: Math.min(100, Math.round((p.projected_stock / Math.max(base, 25)) * 100)),
        })),
      };
    }).filter((x): x is NonNullable<typeof x> => x !== null);
  }, [forecastSeries]);

  const criticalLine = useMemo(() => {
    if (!lines.length) return null;
    return lines.reduce((worst, cur) =>
      cur.series.days_until_stockout < worst.series.days_until_stockout ? cur : worst
    );
  }, [lines]);

  const width = 540;
  const height = 225;
  const padL = 40;
  const padR = 18;
  const padT = 22;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const maxY = useMemo(() => {
    if (unitMode === 'normalized') return 100;
    let peak = 16;
    for (const line of lines) {
      for (const v of line.values) {
        if (v.raw > peak) peak = v.raw;
      }
    }
    return Math.ceil(peak / 5) * 5;
  }, [lines, unitMode]);

  const xForDay = (day: number) => padL + (day / 14) * plotW;
  const yForVal = (val: number) => padT + plotH - (Math.min(maxY, Math.max(0, val)) / maxY) * plotH;

  const buildSmoothPath = (pts: { x: number; y: number }[]) => {
    if (pts.length === 0) return '';
    if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
    let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i];
      const p1 = pts[i + 1];
      const cx = (p0.x + p1.x) / 2;
      d += ` C ${cx.toFixed(1)} ${p0.y.toFixed(1)}, ${cx.toFixed(1)} ${p1.y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
    }
    return d;
  };

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((r) => Math.round(maxY * r));
  const xTicks = [
    { day: 0, label: 'Today' },
    { day: 3, label: '3 Days' },
    { day: 7, label: '7 Days' },
    { day: 14, label: '14 Days' },
  ];

  // Stockout marker point
  const stockoutDay = criticalLine ? Math.min(14, criticalLine.series.days_until_stockout) : null;
  const showCallout = criticalLine && criticalLine.series.days_until_stockout <= 14;
  const markerX = stockoutDay !== null ? xForDay(stockoutDay) : 0;
  const markerY = yForVal(0);

  return (
    <div className="glass-panel rounded-2xl p-4 flex flex-col justify-start gap-3 h-full">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center text-sky-400">
            <TrendingDown className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-white leading-tight">Predictive Stockout Forecast</h3>
            <p className="text-[11px] text-slate-400">
              14-day FEFO depletion across highest-risk facilities
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 bg-slate-900/80 border border-slate-700/80 rounded-lg p-0.5 text-[11px]" role="group" aria-label="Forecast unit mode">
          <button
            type="button"
            aria-pressed={unitMode === 'units'}
            onClick={() => setUnitMode('units')}
            className={`px-2 py-0.5 rounded-md font-medium transition cursor-pointer ${
              unitMode === 'units' ? 'bg-sky-500/25 text-sky-200' : 'text-slate-400 hover:text-white'
            }`}
          >
            Units
          </button>
          <button
            type="button"
            aria-pressed={unitMode === 'normalized'}
            onClick={() => setUnitMode('normalized')}
            className={`px-2 py-0.5 rounded-md font-medium transition cursor-pointer ${
              unitMode === 'normalized' ? 'bg-sky-500/25 text-sky-200' : 'text-slate-400 hover:text-white'
            }`}
          >
            % Cap
          </button>
        </div>
      </div>

      {/* Legend Pills */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2 px-1">
        <div className="flex flex-wrap items-center gap-3">
          {lines.map((line) => {
            const isSelected = selectedMedicineId === line.id;
            return (
              <button
                key={line.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelectMedicine?.(line.id)}
                className={`flex items-center gap-1.5 text-[11px] font-medium px-2 py-0.5 rounded-full border transition cursor-pointer ${
                  isSelected
                    ? 'bg-slate-800 border-sky-400/50 text-white'
                    : 'border-transparent text-slate-300 hover:text-white hover:bg-slate-800/60'
                }`}
                title={`${line.series.focus_facility_code}: ${line.series.days_until_stockout}d coverage`}
              >
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: line.color }} />
                <span>{line.label}</span>
                <span className="text-slate-400 font-mono-num">
                  ({line.series.focus_facility_code.replace('Facility ', 'Fac ')})
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Interactive SVG Plot */}
      <div className="relative w-full">
        <svg
          role="img"
          aria-label="Predictive stockout forecast chart for Medicine X, Medicine Y, and Medicine Z over 14 days"
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto overflow-visible select-none"
          onMouseLeave={() => setHoverDay(null)}
        >
          <defs>
            {lines.map((l) => (
              <linearGradient key={l.id} id={`area-${l.id}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={l.color} stopOpacity="0.22" />
                <stop offset="100%" stopColor={l.color} stopOpacity="0.0" />
              </linearGradient>
            ))}
          </defs>

          {/* Horizontal Grid Lines */}
          {yTicks.map((t) => {
            const y = yForVal(t);
            return (
              <g key={t}>
                <line
                  x1={padL}
                  y1={y}
                  x2={width - padR}
                  y2={y}
                  stroke="rgba(148, 163, 184, 0.12)"
                  strokeDasharray={t === 0 ? undefined : '3 4'}
                />
                <text
                  x={padL - 8}
                  y={y + 3.5}
                  textAnchor="end"
                  className="fill-slate-400 text-[10px] font-mono-num"
                >
                  {unitMode === 'normalized' ? `${t}%` : t}
                </text>
              </g>
            );
          })}

          {/* X Axis Labels */}
          {xTicks.map((tick) => {
            const x = xForDay(tick.day);
            return (
              <g key={tick.day}>
                <line
                  x1={x}
                  y1={padT}
                  x2={x}
                  y2={height - padB}
                  stroke="rgba(148, 163, 184, 0.08)"
                />
                <text
                  x={x}
                  y={height - 10}
                  textAnchor="middle"
                  className="fill-slate-400 text-[10.5px] font-medium"
                >
                  {tick.label}
                </text>
              </g>
            );
          })}

          {/* Trajectory Curves */}
          {lines.map((line) => {
            const coords = line.values.map((v) => ({
              x: xForDay(v.day),
              y: yForVal(unitMode === 'normalized' ? v.pct : v.raw),
            }));
            const pathD = buildSmoothPath(coords);
            const areaD = `${pathD} L ${coords[coords.length - 1].x.toFixed(1)} ${yForVal(0).toFixed(1)} L ${coords[0].x.toFixed(1)} ${yForVal(0).toFixed(1)} Z`;
            return (
              <g key={line.id}>
                <path d={areaD} fill={`url(#area-${line.id})`} />
                <path
                  d={pathD}
                  fill="none"
                  stroke={line.color}
                  strokeWidth={selectedMedicineId === line.id ? 3.2 : 2.4}
                  strokeLinecap="round"
                  style={{ filter: `drop-shadow(0 0 6px ${line.glow})` }}
                />
              </g>
            );
          })}

          {/* Critical Stockout Callout Pin */}
          {showCallout && criticalLine && (
            <g>
              <line
                x1={markerX}
                y1={padT + 38}
                x2={markerX}
                y2={markerY}
                stroke="#fb7185"
                strokeWidth="1.2"
                strokeDasharray="3 3"
              />
              <circle cx={markerX} cy={markerY} r="7" fill="rgba(251,113,133,0.28)" className="pulse-ring" />
              <circle cx={markerX} cy={markerY} r="4" fill="#fb7185" stroke="#081122" strokeWidth="1.5" />
              <g transform={`translate(${Math.min(width - 155, Math.max(padL + 6, markerX - 66))}, ${padT + 2})`}>
                <rect
                  width="136"
                  height="38"
                  rx="8"
                  fill="#dc2626"
                  fillOpacity="0.94"
                  stroke="#fda4af"
                  strokeWidth="1"
                />
                <text x="68" y="16" textAnchor="middle" className="fill-white text-[10.5px] font-bold">
                  Stockout Risk in {Math.round(criticalLine.series.days_until_stockout)} Days
                </text>
                <text x="68" y="30" textAnchor="middle" className="fill-rose-100 text-[9.5px] font-medium">
                  {criticalLine.series.focus_facility_code} · {criticalLine.label}
                </text>
              </g>
            </g>
          )}

          {/* Hover Crosshair & Interactive Hit Bands */}
          {hoverDay !== null && (
            <line
              x1={xForDay(hoverDay)}
              y1={padT}
              x2={xForDay(hoverDay)}
              y2={height - padB}
              stroke="rgba(56, 189, 248, 0.55)"
              strokeWidth="1.2"
            />
          )}

          {Array.from({ length: 15 }, (_, day) => {
            const bandW = plotW / 14;
            const bx = xForDay(day) - bandW / 2;
            return (
              <rect
                key={day}
                x={Math.max(padL, bx)}
                y={padT}
                width={bandW}
                height={plotH}
                fill="transparent"
                className="cursor-crosshair"
                onMouseEnter={() => setHoverDay(day)}
              />
            );
          })}
        </svg>

        {/* Floating Tooltip */}
        {hoverDay !== null && (
          <div className="mt-1 px-3 py-2 rounded-xl bg-slate-950/90 border border-sky-400/30 flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <span className="font-semibold text-sky-300 font-mono-num">
              {hoverDay === 0 ? 'Today (Day 0)' : `Forecast Day +${hoverDay}`}
            </span>
            <div className="flex flex-wrap items-center gap-3">
              {lines.map((l) => {
                const pt = l.values[hoverDay];
                return (
                  <span key={l.id} className="flex items-center gap-1.5 font-mono-num">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: l.color }} />
                    <span className="text-slate-300">{l.label}:</span>
                    <span className="font-bold text-white">{pt?.raw.toFixed(1)}</span>
                  </span>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {!showCallout && (
        <div className="mt-1 flex items-center gap-1.5 text-[11px] text-emerald-300/90 bg-emerald-500/10 border border-emerald-400/25 rounded-lg px-2.5 py-1.5">
          <Info className="w-3.5 h-3.5 shrink-0" />
          <span>Spotlight medicines are stabilized across the 14-day window with active transfers/orders.</span>
        </div>
      )}
    </div>
  );
};
