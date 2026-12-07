import React, { useMemo, useState } from 'react';
import { MapPin, ArrowRight, Snowflake, ShieldAlert, CheckCircle2 } from 'lucide-react';
import type { FacilityNode, RouteConstraint, TransferRecord } from '../types/supply';

interface NetworkMapProps {
  facilities: FacilityNode[];
  routes: RouteConstraint[];
  transfers: TransferRecord[];
  onSelectFacility?: (facId: string) => void;
}

export const NetworkMap: React.FC<NetworkMapProps> = ({
  facilities,
  routes,
  transfers,
  onSelectFacility,
}) => {
  const [selectedId, setSelectedId] = useState<string>(facilities[0]?.id ?? 'FAC-A');

  const facMap = useMemo(() => {
    const map: Record<string, FacilityNode> = {};
    for (const f of facilities) map[f.id] = f;
    return map;
  }, [facilities]);

  // Unique undirected edges for rendering background corridors
  const corridorEdges = useMemo(() => {
    const seen = new Set<string>();
    const list: RouteConstraint[] = [];
    for (const r of routes) {
      const key = [r.from_facility_id, r.to_facility_id].sort().join('-');
      if (!seen.has(key)) {
        seen.add(key);
        list.push(r);
      }
    }
    return list;
  }, [routes]);

  const activeTransfers = useMemo(
    () => transfers.filter((t) => t.status === 'proposed' || t.status === 'in_transit').slice(0, 4),
    [transfers]
  );

  const selectedFac = facMap[selectedId] ?? facilities[0];

  const width = 460;
  const height = 240;
  const toX = (mx: number) => 28 + (mx / 100) * (width - 56);
  const toY = (my: number) => 24 + (my / 100) * (height - 48);

  return (
    <div className="glass-panel rounded-2xl p-4 flex flex-col justify-start gap-3 h-full">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center text-sky-400 shrink-0">
            <MapPin className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-white leading-tight whitespace-nowrap">Facility Overview</h3>
            <p className="text-[11px] text-slate-400">Live supply & transfer corridors</p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-[10px] shrink-0">
          <span className="flex items-center gap-1 text-emerald-300">
            <span className="w-2 h-2 rounded-full bg-emerald-400" /> Surplus
          </span>
          <span className="flex items-center gap-1 text-rose-300">
            <span className="w-2 h-2 rounded-full bg-rose-400" /> At Risk
          </span>
          <span className="flex items-center gap-1 text-sky-300">
            <span className="w-2 h-2 rounded-full bg-sky-400" /> Balanced
          </span>
        </div>
      </div>

      {/* Interactive Network Topology SVG */}
      <div className="relative rounded-xl overflow-hidden border border-sky-400/15 bg-[#050c19]">
        <svg
          role="img"
          aria-label="Regional healthcare facility inventory and redistribution map for Facilities A through E"
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto block select-none"
        >
          <defs>
            <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="rgba(56,189,248,0.06)" strokeWidth="0.8" />
            </pattern>
            <radialGradient id="mapGlow" cx="50%" cy="50%" r="55%">
              <stop offset="0%" stopColor="rgba(14,165,233,0.16)" />
              <stop offset="100%" stopColor="rgba(5,12,25,0)" />
            </radialGradient>
            <marker id="arrowCyan" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#34d399" />
            </marker>
          </defs>

          <rect width={width} height={height} fill="url(#grid)" />
          <rect width={width} height={height} fill="url(#mapGlow)" />

          {/* Regional Highway Corridors */}
          {corridorEdges.map((r) => {
            const f1 = facMap[r.from_facility_id];
            const f2 = facMap[r.to_facility_id];
            if (!f1 || !f2) return null;
            return (
              <line
                key={r.id}
                x1={toX(f1.map_x)}
                y1={toY(f1.map_y)}
                x2={toX(f2.map_x)}
                y2={toY(f2.map_y)}
                stroke={r.cold_chain_capable ? 'rgba(56, 189, 248, 0.20)' : 'rgba(245, 158, 11, 0.18)'}
                strokeWidth={1.2}
                strokeDasharray={r.cold_chain_capable ? undefined : '4 4'}
              />
            );
          })}

          {/* Curved Animated Transfer Flow Arcs */}
          {activeTransfers.map((tr, idx) => {
            const fromF = facMap[tr.from_facility_id];
            const toF = facMap[tr.to_facility_id];
            if (!fromF || !toF) return null;
            const x1 = toX(fromF.map_x);
            const y1 = toY(fromF.map_y);
            const x2 = toX(toF.map_x);
            const y2 = toY(toF.map_y);
            const mx = (x1 + x2) / 2;
            const my = (y1 + y2) / 2 - (18 + (idx % 2) * 14);
            const strokeColor = tr.status === 'in_transit' ? '#38bdf8' : '#34d399';
            return (
              <g key={tr.id}>
                <path
                  d={`M ${x1} ${y1} Q ${mx} ${my} ${x2} ${y2}`}
                  fill="none"
                  stroke={strokeColor}
                  strokeOpacity={0.25}
                  strokeWidth={3}
                />
                <path
                  d={`M ${x1} ${y1} Q ${mx} ${my} ${x2} ${y2}`}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth={1.9}
                  className="animate-dash-flow"
                  markerEnd="url(#arrowCyan)"
                />
                {idx < 2 && (
                  <g transform={`translate(${(x1 + 2 * mx + x2) / 4}, ${(y1 + 2 * my + y2) / 4})`}>
                    <rect x="-24" y="-8" width="48" height="15" rx="5" fill="#041024" stroke={strokeColor} strokeOpacity={0.65} strokeWidth={0.8} />
                    <text x="0" y="2.5" textAnchor="middle" fill={strokeColor} className="text-[7.5px] font-bold font-mono-num">
                      {fromF.id.slice(-1)}→{toF.id.slice(-1)} {tr.quantity}u
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Facility Nodes */}
          {facilities.map((fac) => {
            const cx = toX(fac.map_x);
            const cy = toY(fac.map_y);
            const isSelected = selectedId === fac.id;
            const color =
              fac.status === 'at_risk' ? '#fb7185' : fac.status === 'surplus' ? '#34d399' : '#38bdf8';

            return (
              <g
                key={fac.id}
                role="button"
                tabIndex={0}
                aria-pressed={isSelected}
                aria-label={`${fac.code} ${fac.name}: ${
                  fac.status === 'at_risk'
                    ? `At Risk, ${Math.round(fac.worst_cell.stock)} units of ${fac.worst_cell.medicine_name}`
                    : `${fac.total_units} total units`
                }`}
                className="cursor-pointer focus:outline-none"
                onClick={() => {
                  setSelectedId(fac.id);
                  onSelectFacility?.(fac.id);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setSelectedId(fac.id);
                    onSelectFacility?.(fac.id);
                  }
                }}
              >
                {fac.status !== 'balanced' && (
                  <circle cx={cx} cy={cy} r={13} fill={color} fillOpacity={0.22} className="pulse-ring" />
                )}
                {isSelected && (
                  <circle cx={cx} cy={cy} r={14} fill="none" stroke="#ffffff" strokeWidth={1.3} strokeOpacity={0.65} />
                )}
                <circle
                  cx={cx}
                  cy={cy}
                  r={7.5}
                  fill="#071123"
                  stroke={color}
                  strokeWidth={2.5}
                />
                <circle cx={cx} cy={cy} r={3} fill={color} />

                {/* Floating Label Tag */}
                <g transform={`translate(${cx}, ${cy > height * 0.65 ? cy - 28 : cy + 13})`}>
                  <rect
                    x="-46"
                    y="0"
                    width="92"
                    height="22"
                    rx="6"
                    fill="rgba(7, 17, 35, 0.92)"
                    stroke={color}
                    strokeOpacity={isSelected ? 0.9 : 0.45}
                    strokeWidth={1}
                  />
                  <text x="0" y="10" textAnchor="middle" className="fill-white text-[8.5px] font-bold">
                    {fac.code}
                  </text>
                  <text x="0" y="18.5" textAnchor="middle" fill={color} className="text-[7.5px] font-mono-num">
                    {fac.status === 'at_risk'
                      ? `At Risk (${Math.round(fac.worst_cell.stock)}u)`
                      : fac.status === 'surplus'
                        ? `Surplus (${Math.round(fac.top_surplus_cell.stock)}u)`
                        : `${fac.total_units}u OK`}
                  </text>
                </g>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Selected Facility Micro-Summary */}
      {selectedFac && (
        <div className="mt-2.5 rounded-xl bg-slate-900/75 border border-sky-400/20 px-3 py-2 flex items-center justify-between gap-3 text-xs">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 font-semibold text-white truncate">
              <span>{selectedFac.code}</span>
              <span className="text-slate-400 font-normal truncate">— {selectedFac.name}</span>
              {selectedFac.cold_chain_storage && (
                <span title="2-8C Cold Storage Enabled" className="inline-flex shrink-0">
                  <Snowflake className="w-3.5 h-3.5 text-sky-400" />
                </span>
              )}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-2">
              {selectedFac.status === 'at_risk' ? (
                <span className="text-rose-300 flex items-center gap-1">
                  <ShieldAlert className="w-3 h-3" />
                  Lowest: {selectedFac.worst_cell.medicine_name} ({selectedFac.worst_cell.stock}u ·{' '}
                  {selectedFac.worst_cell.days_until_stockout}d)
                </span>
              ) : (
                <span className="text-emerald-300 flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  Peak Stock: {selectedFac.top_surplus_cell.medicine_name} ({selectedFac.top_surplus_cell.stock}u)
                </span>
              )}
            </div>
          </div>
          <div className="text-right shrink-0 font-mono-num">
            <div className="text-white font-bold">{selectedFac.total_units.toLocaleString()}</div>
            <div className="text-[10px] text-slate-400 flex items-center justify-end gap-0.5">
              Total Units <ArrowRight className="w-2.5 h-2.5" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
