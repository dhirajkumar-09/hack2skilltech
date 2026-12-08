import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Search,
  Snowflake,
  PlusCircle,
  MinusCircle,
  Package,
  ChevronDown,
  ChevronRight,
} from 'lucide-react';
import type { DashboardPayload, InventoryRow } from '../types/supply';

interface InventoryViewProps {
  data: DashboardPayload;
  onAdjustBatch: (payload: {
    facility_id: string;
    medicine_id: string;
    lot_number: string;
    quantity: number;
    days_until_expiry: number;
  }) => Promise<void>;
  onLogConsumption: (payload: {
    facility_id: string;
    medicine_id: string;
    units_consumed: number;
  }) => Promise<void>;
  busy: boolean;
}

export const InventoryView: React.FC<InventoryViewProps> = ({
  data,
  onAdjustBatch,
  onLogConsumption,
  busy,
}) => {
  const [search, setSearch] = useState('');
  const [filterMode, setFilterMode] = useState<'all' | 'at_risk' | 'expiring' | 'cold_chain'>('all');
  const [expandedMedId, setExpandedMedId] = useState<string>('MED-X');

  // Interactive Batch / Consumption Modal states
  const [batchModal, setBatchModal] = useState<{ facId: string; medId: string } | null>(null);
  const [lotNumber, setLotNumber] = useState('LOT-NEW-901');
  const [batchQty, setBatchQty] = useState(40);
  const [batchExp, setBatchExp] = useState(90);

  const [consumeModal, setConsumeModal] = useState<{ facId: string; medId: string } | null>(null);
  const [consumeUnits, setConsumeUnits] = useState(3);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const batchFacRef = useRef<HTMLSelectElement | null>(null);
  const consumeFacRef = useRef<HTMLSelectElement | null>(null);

  const batchOpen = Boolean(batchModal);
  const consumeOpen = Boolean(consumeModal);

  useEffect(() => {
    if (!batchOpen) return;
    previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    batchFacRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setBatchModal(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      if (previousFocusRef.current?.isConnected) previousFocusRef.current.focus();
    };
  }, [batchOpen]);

  useEffect(() => {
    if (!consumeOpen) return;
    previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    consumeFacRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setConsumeModal(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      if (previousFocusRef.current?.isConnected) previousFocusRef.current.focus();
    };
  }, [consumeOpen]);

  const filteredRows = useMemo(() => {
    return data.inventory_matrix.filter((row: InventoryRow) => {
      const q = search.toLowerCase().trim();
      const matchesSearch =
        !q ||
        row.display_name.toLowerCase().includes(q) ||
        row.generic_name.toLowerCase().includes(q) ||
        row.category.toLowerCase().includes(q) ||
        row.sku.toLowerCase().includes(q);
      if (!matchesSearch) return false;

      const cells = Object.values(row.facilities);
      if (filterMode === 'at_risk') {
        return cells.some((c) => c.risk_level === 'critical' || c.risk_level === 'high');
      }
      if (filterMode === 'expiring') {
        return cells.some((c) => c.expiring_soon_units > 0 || c.projected_waste_units > 0);
      }
      if (filterMode === 'cold_chain') {
        return row.cold_chain_required;
      }
      return true;
    });
  }, [data.inventory_matrix, search, filterMode]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-extrabold text-white">Cross-Facility Digital Inventory & Batch Matrix</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Real-time visibility across {data.facilities.length} healthcare facilities and{' '}
            {data.medicines.length} essential medicines with FEFO batch expiration tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setBatchModal({ facId: 'FAC-A', medId: 'MED-X' })}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs transition cursor-pointer"
          >
            <PlusCircle className="w-4 h-4" /> Receive / Edit Batch
          </button>
          <button
            onClick={() => setConsumeModal({ facId: 'FAC-A', medId: 'MED-X' })}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white font-semibold text-xs transition cursor-pointer"
          >
            <MinusCircle className="w-4 h-4 text-amber-300" /> Log Dispensing
          </button>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="glass-panel rounded-2xl p-3.5 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Filter medicines by name, generic name, SKU, or category"
            placeholder="Filter by medicine, generic name, SKU, or category..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-950/80 border border-slate-700/80 text-xs text-white placeholder-slate-400 focus:outline-none focus:border-sky-400"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: 'all', label: `All (${data.inventory_matrix.length})` },
            { id: 'at_risk', label: 'At Stockout Risk' },
            { id: 'expiring', label: 'Expiring <=30d' },
            { id: 'cold_chain', label: 'Cold-Chain 2-8°C' },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => setFilterMode(f.id as typeof filterMode)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                filterMode === f.id
                  ? 'bg-sky-500/25 text-sky-200 border border-sky-400/45'
                  : 'bg-slate-900/70 text-slate-400 hover:text-white border border-slate-800'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Matrix Table */}
      <div className="glass-panel rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">
              Cross-Facility Digital Inventory and FEFO Batch Coverage Matrix across all 24 essential medicines
            </caption>
            <thead>
              <tr className="border-b border-slate-800 bg-slate-900/60 text-[11px] uppercase tracking-wider text-slate-400">
                <th scope="col" className="py-3 px-4 font-semibold">Medicine / SKU</th>
                {data.facilities.map((fac) => (
                  <th key={fac.id} scope="col" className="py-3 px-3 font-semibold text-center">
                    {fac.code}
                  </th>
                ))}
                <th scope="col" className="py-3 px-4 font-semibold text-right">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {filteredRows.map((row) => {
                const expanded = expandedMedId === row.id;
                return (
                  <React.Fragment key={row.id}>
                    <tr
                      onClick={() => setExpandedMedId(expanded ? '' : row.id)}
                      className="hover:bg-slate-900/50 transition cursor-pointer"
                    >
                      <td className="py-3 px-4">
                        <button
                          type="button"
                          aria-expanded={expanded}
                          onClick={(e) => {
                            e.stopPropagation();
                            setExpandedMedId(expanded ? '' : row.id);
                          }}
                          className="flex items-center gap-2 text-left w-full cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded"
                        >
                          {expanded ? (
                            <ChevronDown className="w-4 h-4 text-sky-400 shrink-0" aria-hidden="true" />
                          ) : (
                            <ChevronRight className="w-4 h-4 text-slate-500 shrink-0" aria-hidden="true" />
                          )}
                          <div>
                            <div className="font-bold text-white flex items-center gap-1.5">
                              <span>{row.display_name}</span>
                              {row.cold_chain_required && (
                                <span title="Cold-Chain Required" className="inline-flex">
                                  <Snowflake className="w-3.5 h-3.5 text-sky-400" aria-label="Cold-chain required" />
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              {row.generic_name} · <span className="font-mono-num text-slate-500">{row.sku}</span>
                            </div>
                          </div>
                        </button>
                      </td>

                      {data.facilities.map((fac) => {
                        const cell = row.facilities[fac.id];
                        const badgeCls =
                          cell.risk_level === 'critical'
                            ? 'text-rose-300 bg-rose-500/15 border-rose-500/40'
                            : cell.risk_level === 'high'
                              ? 'text-amber-300 bg-amber-500/15 border-amber-500/40'
                              : cell.projected_waste_units > 3
                                ? 'text-emerald-300 bg-emerald-500/15 border-amber-400/45'
                                : 'text-slate-200 bg-slate-900/60 border-slate-800';
                        return (
                          <td key={fac.id} className="py-2.5 px-2 text-center">
                            <div className={`inline-flex flex-col items-center px-2.5 py-1 rounded-lg border min-w-[78px] ${badgeCls}`}>
                              <span className="font-bold font-mono-num">{cell.stock}</span>
                              <span className="text-[10px] font-mono-num opacity-85">
                                {cell.days_until_stockout.toFixed(1)}d
                              </span>
                            </div>
                          </td>
                        );
                      })}

                      <td className="py-3 px-4 text-right font-mono-num font-bold text-white">
                        {row.total_network_stock}
                      </td>
                    </tr>

                    {expanded && (
                      <tr className="bg-slate-950/60">
                        <td colSpan={data.facilities.length + 2} className="p-4">
                          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
                            {data.facilities.map((fac) => {
                              const cell = row.facilities[fac.id];
                              return (
                                <div
                                  key={fac.id}
                                  className="rounded-xl bg-slate-900/80 border border-slate-800 p-3 space-y-2"
                                >
                                  <div className="flex items-center justify-between">
                                    <span className="font-bold text-white text-xs">{fac.code}</span>
                                    <span className="text-[10px] font-mono-num text-sky-300">
                                      Burn: {cell.avg_daily_demand}/d ({cell.trend_pct_7d >= 0 ? '+' : ''}
                                      {cell.trend_pct_7d}%)
                                    </span>
                                  </div>
                                  <div className="text-[11px] text-slate-400 flex justify-between">
                                    <span>Safety: {cell.safety_stock}</span>
                                    <span>ROP: {cell.reorder_point}</span>
                                  </div>
                                  <div className="space-y-1.5 pt-1 border-t border-slate-800">
                                    {cell.batches.map((b) => (
                                      <div
                                        key={b.id}
                                        className="flex items-center justify-between text-[11px] bg-slate-950/70 rounded-lg px-2 py-1"
                                      >
                                        <span className="flex items-center gap-1 font-mono-num text-slate-300">
                                          <Package className="w-3 h-3 text-sky-400" />
                                          {b.lot_number}
                                        </span>
                                        <span className="font-mono-num">
                                          <strong className="text-white">{b.quantity}u</strong> ·{' '}
                                          <span
                                            className={
                                              b.days_until_expiry <= 30 ? 'text-amber-300 font-semibold' : 'text-slate-400'
                                            }
                                          >
                                            {b.days_until_expiry}d exp
                                          </span>
                                        </span>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Receive / Edit Batch Modal */}
      {batchModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="batch-modal-title"
          onKeyDown={(e) => {
            if (e.key === 'Escape') setBatchModal(null);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-xs p-4"
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await onAdjustBatch({
                facility_id: batchModal.facId,
                medicine_id: batchModal.medId,
                lot_number: lotNumber,
                quantity: batchQty,
                days_until_expiry: batchExp,
              });
              setBatchModal(null);
            }}
            className="glass-panel w-full max-w-md rounded-2xl p-5 space-y-4"
          >
            <h3 id="batch-modal-title" className="text-base font-bold text-white">
              Receive / Update Medicine Batch
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label htmlFor="batch-fac" className="block text-slate-400 mb-1">
                  Facility
                </label>
                <select
                  ref={batchFacRef}
                  id="batch-fac"
                  value={batchModal.facId}
                  onChange={(e) => setBatchModal({ ...batchModal, facId: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white"
                >
                  {data.facilities.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.code} — {f.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="batch-med" className="block text-slate-400 mb-1">
                  Medicine
                </label>
                <select
                  id="batch-med"
                  value={batchModal.medId}
                  onChange={(e) => setBatchModal({ ...batchModal, medId: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white"
                >
                  {data.medicines.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name} ({m.generic_name})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="batch-lot" className="block text-slate-400 mb-1">
                  Lot Number
                </label>
                <input
                  id="batch-lot"
                  type="text"
                  value={lotNumber}
                  onChange={(e) => setLotNumber(e.target.value)}
                  required
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white font-mono-num"
                />
              </div>
              <div>
                <label htmlFor="batch-qty" className="block text-slate-400 mb-1">
                  Quantity (units)
                </label>
                <input
                  id="batch-qty"
                  type="number"
                  min={0}
                  value={batchQty}
                  onChange={(e) => setBatchQty(Number(e.target.value))}
                  required
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white font-mono-num"
                />
              </div>
              <div className="col-span-2">
                <label htmlFor="batch-exp" className="block text-slate-400 mb-1">
                  Days Until Expiry
                </label>
                <input
                  id="batch-exp"
                  type="number"
                  min={1}
                  max={730}
                  value={batchExp}
                  onChange={(e) => setBatchExp(Number(e.target.value))}
                  required
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white font-mono-num"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setBatchModal(null)}
                className="px-4 py-2 rounded-xl bg-slate-800 text-xs text-slate-300 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busy}
                className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs cursor-pointer"
              >
                Save & Recalculate AI
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Log Consumption Modal */}
      {consumeModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="consume-modal-title"
          onKeyDown={(e) => {
            if (e.key === 'Escape') setConsumeModal(null);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-xs p-4"
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await onLogConsumption({
                facility_id: consumeModal.facId,
                medicine_id: consumeModal.medId,
                units_consumed: consumeUnits,
              });
              setConsumeModal(null);
            }}
            className="glass-panel w-full max-w-md rounded-2xl p-5 space-y-4"
          >
            <h3 id="consume-modal-title" className="text-base font-bold text-white">
              Log Clinical Dispensing Event
            </h3>
            <div className="space-y-3 text-xs">
              <div>
                <label htmlFor="consume-fac" className="block text-slate-400 mb-1">
                  Facility
                </label>
                <select
                  ref={consumeFacRef}
                  id="consume-fac"
                  value={consumeModal.facId}
                  onChange={(e) => setConsumeModal({ ...consumeModal, facId: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white"
                >
                  {data.facilities.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.code} — {f.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="consume-med" className="block text-slate-400 mb-1">
                  Medicine
                </label>
                <select
                  id="consume-med"
                  value={consumeModal.medId}
                  onChange={(e) => setConsumeModal({ ...consumeModal, medId: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white"
                >
                  {data.medicines.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name} ({m.generic_name})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="consume-units" className="block text-slate-400 mb-1">
                  Units Dispensed
                </label>
                <input
                  id="consume-units"
                  type="number"
                  min={0.5}
                  step={0.5}
                  value={consumeUnits}
                  onChange={(e) => setConsumeUnits(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white font-mono-num"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConsumeModal(null)}
                className="px-4 py-2 rounded-xl bg-slate-800 text-xs text-slate-300 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busy}
                className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs cursor-pointer"
              >
                Deduct FEFO & Update Trend
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
