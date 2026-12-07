import React, { useState } from 'react';
import { ShoppingCart, PackageCheck, Clock, Sparkles, Truck } from 'lucide-react';
import type { DashboardPayload } from '../types/supply';

interface ProcurementViewProps {
  data: DashboardPayload;
  onPlaceOrder: (medId: string, facId: string, qty: number, actor: string) => Promise<void>;
  onReceiveOrder: (poId: string) => Promise<void>;
  busy: boolean;
}

export const ProcurementView: React.FC<ProcurementViewProps> = ({
  data,
  onPlaceOrder,
  onReceiveOrder,
  busy,
}) => {
  const [approver, setApprover] = useState('Regional Procurement Lead');
  const [customQtys, setCustomQtys] = useState<Record<string, number>>({});

  const facMap = Object.fromEntries(data.facilities.map((f) => [f.id, f]));
  const medMap = Object.fromEntries(data.medicines.map((m) => [m.id, m]));

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-white">Intelligent Procurement Planning</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Calculates Reorder Points (ROP) & order quantities after coordinating inter-facility transfers and vendor lead times.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <label htmlFor="procurement-approver" className="text-slate-400">
            Approving Lead:
          </label>
          <input
            id="procurement-approver"
            type="text"
            value={approver}
            maxLength={120}
            onChange={(e) => setApprover(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-white w-56"
          />
        </div>
      </div>

      <div className="space-y-3">
        {data.purchase_orders.map((po) => {
          const med = medMap[po.medicine_id];
          const fac = facMap[po.target_facility_id];
          const qtyValue = customQtys[po.id] ?? po.quantity;
          const badgeCls =
            po.urgency === 'emergency'
              ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
              : po.urgency === 'high'
                ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
                : 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40';

          return (
            <div key={po.id} className="glass-panel rounded-2xl p-4 md:p-5 space-y-3">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-xl bg-indigo-500/15 border border-indigo-400/35 flex items-center justify-center text-indigo-300 shrink-0">
                    <ShoppingCart className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-extrabold text-white">
                        {med?.display_name} ({med?.generic_name})
                      </span>
                      <span className={`text-[10.5px] uppercase font-bold px-2 py-0.5 rounded-full border ${badgeCls}`}>
                        {po.urgency} · {po.status.replace('_', ' ')}
                      </span>
                    </div>
                    <div className="text-xs text-slate-300 mt-1 flex flex-wrap items-center gap-3 font-mono-num">
                      <span>Target Hub: <strong className="text-sky-300">{fac?.code}</strong></span>
                      <span>Lead Time: <strong className="text-white">{po.lead_time_days} days</strong></span>
                      <span>Regional ROP: {po.reorder_point}</span>
                      <span>Regional Stock: {po.net_regional_stock}</span>
                      {po.covered_by_transfer_units > 0 && (
                        <span className="text-emerald-300">
                          +{po.covered_by_transfer_units}u bridged via transfer
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {po.status === 'recommended' && (
                    <>
                      <div className="flex items-center gap-1.5 bg-slate-950 border border-slate-700 rounded-xl px-2.5 py-1.5 text-xs">
                        <label htmlFor={`po-qty-${po.id}`} className="text-slate-400">
                          Qty:
                        </label>
                        <input
                          id={`po-qty-${po.id}`}
                          type="number"
                          min={med?.min_order_qty ?? 10}
                          max={1000000}
                          step={med?.pack_size ?? 10}
                          value={qtyValue}
                          onChange={(e) =>
                            setCustomQtys((prev) => ({ ...prev, [po.id]: Number(e.target.value) }))
                          }
                          className="w-20 bg-transparent text-white font-mono-num font-bold focus:outline-none"
                        />
                      </div>
                      <button
                        disabled={busy}
                        onClick={() => onPlaceOrder(po.medicine_id, po.target_facility_id, qtyValue, approver)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-bold text-xs transition cursor-pointer disabled:opacity-50"
                      >
                        <Truck className="w-4 h-4" /> Place Order (${(qtyValue * (med?.unit_cost ?? 10)).toLocaleString()})
                      </button>
                    </>
                  )}
                  {po.status === 'in_transit' && (
                    <button
                      disabled={busy}
                      onClick={() => onReceiveOrder(po.id)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs transition cursor-pointer disabled:opacity-50"
                    >
                      <PackageCheck className="w-4 h-4" /> Confirm Shipment Received (ETA Day {po.eta_day})
                    </button>
                  )}
                </div>
              </div>

              <div className="pt-2 border-t border-slate-800/80 text-xs space-y-1">
                <div className="text-indigo-300 font-semibold flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> Procurement Intelligence Breakdown
                </div>
                <p className="text-slate-200">{po.explanation}</p>
                <ul className="list-disc pl-4 text-[11px] text-slate-400 space-y-0.5">
                  {po.causal_factors.map((cf, idx) => (
                    <li key={idx}>{cf}</li>
                  ))}
                </ul>
              </div>
            </div>
          );
        })}

        {data.purchase_orders.length === 0 && (
          <div className="glass-panel rounded-2xl p-6 text-center text-xs text-emerald-300 flex items-center justify-center gap-2">
            <Clock className="w-4 h-4" /> All network facilities are above reorder thresholds. No purchase orders pending.
          </div>
        )}
      </div>
    </div>
  );
};
