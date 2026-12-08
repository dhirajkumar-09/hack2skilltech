import React, { useEffect, useRef, useState } from 'react';
import {
  X,
  ShieldAlert,
  ArrowLeftRight,
  ShoppingCart,
  CheckCircle2,
  Sparkles,
  Clock,
  Truck,
} from 'lucide-react';
import type { AIRecommendation, DashboardPayload } from '../types/supply';

interface DecisionModalProps {
  recommendation: AIRecommendation | null;
  dashboard: DashboardPayload;
  onClose: () => void;
  onApproveTransfer: (transferId: string, actor: string) => Promise<void>;
  onPlaceOrder: (medId: string, facId: string, qty: number, actor: string) => Promise<void>;
  busy: boolean;
}

export const DecisionModal: React.FC<DecisionModalProps> = ({
  recommendation,
  dashboard,
  onClose,
  onApproveTransfer,
  onPlaceOrder,
  busy,
}) => {
  const [actor, setActor] = useState('Dr. Elena Vance (Chief Pharmacist)');
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  const isOpen = Boolean(recommendation);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!isOpen) return;
    previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseRef.current();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      if (previousFocusRef.current?.isConnected) {
        previousFocusRef.current.focus();
      }
    };
  }, [isOpen]);

  if (!recommendation) return null;

  const linkedTransfer = recommendation.linked_transfer_id
    ? dashboard.transfers.find((t) => t.id === recommendation.linked_transfer_id)
    : dashboard.transfers.find(
        (t) =>
          t.status === 'proposed' &&
          t.medicine_id === recommendation.medicine_id &&
          t.to_facility_id === recommendation.facility_id
      );

  const linkedPo = recommendation.linked_po_id
    ? dashboard.purchase_orders.find((p) => p.id === recommendation.linked_po_id)
    : dashboard.purchase_orders.find(
        (p) => p.status === 'recommended' && p.medicine_id === recommendation.medicine_id
      );

  const facMap = Object.fromEntries(dashboard.facilities.map((f) => [f.id, f]));
  const medMap = Object.fromEntries(dashboard.medicines.map((m) => [m.id, m]));

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="decision-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm p-4"
    >
      <div className="glass-panel w-full max-w-2xl rounded-2xl border border-sky-400/30 overflow-hidden shadow-2xl">
        {/* Header */}
        <div className="px-6 py-4 border-b border-sky-400/15 flex items-start justify-between gap-4 bg-slate-900/60">
          <div className="flex items-center gap-3">
            <div
              className={`w-10 h-10 rounded-xl flex items-center justify-center border ${
                recommendation.kind === 'stockout'
                  ? 'bg-rose-500/20 border-rose-400/40 text-rose-300'
                  : recommendation.kind === 'redistribution'
                    ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-300'
                    : 'bg-indigo-500/20 border-indigo-400/40 text-indigo-300'
              }`}
            >
              {recommendation.kind === 'stockout' ? (
                <ShieldAlert className="w-5 h-5" aria-hidden="true" />
              ) : recommendation.kind === 'redistribution' ? (
                <ArrowLeftRight className="w-5 h-5" aria-hidden="true" />
              ) : (
                <ShoppingCart className="w-5 h-5" aria-hidden="true" />
              )}
            </div>
            <div>
              <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-sky-300 font-semibold">
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" /> Explainable AI Decision Intelligence
              </div>
              <h3 id="decision-modal-title" className="text-lg font-bold text-white">
                {recommendation.title}
              </h3>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close decision modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          <p className="text-sm text-slate-200 font-medium bg-slate-900/70 border border-slate-700/80 rounded-xl px-4 py-3">
            {recommendation.subtitle}
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-rose-300 font-semibold mb-1">
                1. Why Shortage / Risk Occurs
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">{recommendation.why}</p>
            </div>
            <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-amber-300 font-semibold mb-1">
                2. Facilities & Scope Affected
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">{recommendation.affected}</p>
            </div>
          </div>

          <div className="rounded-xl bg-sky-950/30 border border-sky-400/25 p-4">
            <div className="text-[11px] uppercase tracking-wider text-sky-300 font-semibold mb-1.5">
              3. Recommended Supply-Chain Intervention
            </div>
            <p className="text-sm text-white leading-relaxed">{recommendation.recommended_action}</p>
          </div>

          {/* Linked Transfer Details & Constraints */}
          {linkedTransfer && (
            <div className="rounded-xl bg-slate-900/70 border border-emerald-400/25 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-bold text-emerald-300">
                  <Truck className="w-4 h-4" />
                  Transfer Proposal: {facMap[linkedTransfer.from_facility_id]?.code} →{' '}
                  {facMap[linkedTransfer.to_facility_id]?.code} ({linkedTransfer.quantity}{' '}
                  {medMap[linkedTransfer.medicine_id]?.unit_label})
                </div>
                <span className="text-xs font-mono-num px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-200 border border-emerald-400/30">
                  AI Confidence {linkedTransfer.ai_confidence}%
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-slate-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Coverage Impact</div>
                  <div className="text-xs font-bold font-mono-num text-white mt-0.5">
                    <span className="text-rose-300">{linkedTransfer.recipient_days_before}d</span> →{' '}
                    <span className="text-emerald-300">{linkedTransfer.recipient_days_after}d</span>
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Transit & Lot</div>
                  <div className="text-xs font-bold font-mono-num text-sky-200 mt-0.5">
                    {linkedTransfer.transit_hours}h · {linkedTransfer.lot_number}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Expiry Rescued</div>
                  <div className="text-xs font-bold font-mono-num text-amber-300 mt-0.5">
                    {linkedTransfer.expiry_units_saved} units (${linkedTransfer.value_saved.toFixed(0)})
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {linkedTransfer.constraint_checks.map((chk) => (
                  <div
                    key={chk.name}
                    className="flex items-start gap-2 text-[11px] bg-slate-950/50 rounded-lg px-2.5 py-2 border border-slate-800"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="font-semibold text-slate-200">{chk.name}</div>
                      <div className="text-slate-400">{chk.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Linked PO Details */}
          {!linkedTransfer && linkedPo && (
            <div className="rounded-xl bg-slate-900/70 border border-indigo-400/25 p-4 space-y-2">
              <div className="flex items-center justify-between text-xs font-bold text-indigo-300">
                <span className="flex items-center gap-1.5">
                  <Clock className="w-4 h-4" /> Procurement Order Plan: {linkedPo.quantity} units
                </span>
                <span className="font-mono-num">Est. ${linkedPo.estimated_cost.toLocaleString()}</span>
              </div>
              <ul className="space-y-1 text-xs text-slate-300 list-disc pl-4">
                {linkedPo.causal_factors.map((cf, i) => (
                  <li key={i}>{cf}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Authorization Input */}
          {(linkedTransfer?.status === 'proposed' || linkedPo?.status === 'recommended') && (
            <div className="flex flex-col sm:flex-row sm:items-center gap-3 pt-2 border-t border-slate-800">
              <div className="flex-1">
                <label htmlFor="decision-actor-input" className="block text-[11px] text-slate-400 mb-1">
                  Authorized Personnel
                </label>
                <input
                  id="decision-actor-input"
                  type="text"
                  value={actor}
                  maxLength={120}
                  onChange={(e) => setActor(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-white focus:outline-none focus:border-sky-400"
                />
              </div>

              {linkedTransfer && linkedTransfer.status === 'proposed' && (
                <button
                  disabled={busy}
                  onClick={async () => {
                    await onApproveTransfer(linkedTransfer.id, actor);
                    onClose();
                  }}
                  className="sm:mt-5 px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs transition cursor-pointer disabled:opacity-50"
                >
                  Authorize & Dispatch Transfer
                </button>
              )}

              {!linkedTransfer && linkedPo && linkedPo.status === 'recommended' && (
                <button
                  disabled={busy}
                  onClick={async () => {
                    await onPlaceOrder(linkedPo.medicine_id, linkedPo.target_facility_id, linkedPo.quantity, actor);
                    onClose();
                  }}
                  className="sm:mt-5 px-4 py-2.5 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-bold text-xs transition cursor-pointer disabled:opacity-50"
                >
                  Approve & Place Purchase Order
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
