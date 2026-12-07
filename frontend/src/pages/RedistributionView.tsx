import React, { useState } from 'react';
import {
  ArrowLeftRight,
  CheckCircle2,
  XCircle,
  Truck,
  Snowflake,
  ShieldCheck,
  Sparkles,
  AlertCircle,
} from 'lucide-react';
import { api } from '../api/client';
import type { DashboardPayload } from '../types/supply';

interface RedistributionViewProps {
  data: DashboardPayload;
  onApprove: (transferId: string, actor: string, notes?: string) => Promise<void>;
  onComplete: (transferId: string) => Promise<void>;
  onReject: (transferId: string, actor: string, notes?: string) => Promise<void>;
  onUpdateDashboard: (next: DashboardPayload) => void;
  busy: boolean;
}

export const RedistributionView: React.FC<RedistributionViewProps> = ({
  data,
  onApprove,
  onComplete,
  onReject,
  onUpdateDashboard,
  busy,
}) => {
  const [actor, setActor] = useState('Dr. Elena Vance (Chief Pharmacist)');
  const [statusFilter, setStatusFilter] = useState<'all' | 'proposed' | 'in_transit' | 'completed'>('all');

  // Custom Feasibility Checker state
  const [customMed, setCustomMed] = useState('MED-05');
  const [customFrom, setCustomFrom] = useState('FAC-D');
  const [customTo, setCustomTo] = useState('FAC-E');
  const [customQty, setCustomQty] = useState(15);
  const [checkResult, setCheckResult] = useState<{
    feasible: boolean;
    warnings: string[];
    checks: { name: string; passed: boolean; detail: string }[];
    donor_days_after: number;
    recipient_days_before: number;
    recipient_days_after: number;
    estimated_cost: number;
    transit_hours: number;
  } | null>(null);
  const [checking, setChecking] = useState(false);

  const facMap = Object.fromEntries(data.facilities.map((f) => [f.id, f]));
  const medMap = Object.fromEntries(data.medicines.map((m) => [m.id, m]));

  const visibleTransfers = data.transfers.filter((t) =>
    statusFilter === 'all' ? true : t.status === statusFilter
  );

  const runCustomCheck = async (executeImmediately: boolean) => {
    setChecking(true);
    try {
      const res = await api.checkOrExecuteCustomTransfer({
        medicine_id: customMed,
        from_facility_id: customFrom,
        to_facility_id: customTo,
        quantity: customQty,
        authorized_by: actor,
        execute_immediately: executeImmediately,
      });
      setCheckResult(res);
      if (res.dashboard) onUpdateDashboard(res.dashboard);
    } catch (err) {
      setCheckResult({
        feasible: false,
        warnings: [err instanceof Error ? err.message : 'Invalid route'],
        checks: [],
        donor_days_after: 0,
        recipient_days_before: 0,
        recipient_days_after: 0,
        estimated_cost: 0,
        transit_hours: 0,
      });
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-white">Smart Resource Redistribution Command</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            AI matches surplus & expiring lots with at-risk facilities under cold-chain, transit, and safety-buffer constraints.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <label htmlFor="redistribution-actor" className="text-slate-400">
            Authorizing Officer:
          </label>
          <input
            id="redistribution-actor"
            type="text"
            value={actor}
            maxLength={120}
            onChange={(e) => setActor(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-white w-60"
          />
        </div>
      </div>

      {/* Constraint Alert Notes (e.g., Cold-chain block explanations) */}
      {data.constraint_notes.length > 0 && (
        <div className="rounded-xl bg-amber-950/35 border border-amber-500/35 p-3.5 text-xs text-amber-200 space-y-1">
          <div className="font-bold flex items-center gap-1.5">
            <AlertCircle className="w-4 h-4 text-amber-400" /> AI Constraint Guardrails Applied
          </div>
          {data.constraint_notes.map((n, i) => (
            <div key={i} className="text-amber-100/85">
              • {n.reason}
            </div>
          ))}
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { id: 'all', label: `All (${data.transfers.length})` },
          { id: 'proposed', label: `AI Proposals (${data.transfers.filter((t) => t.status === 'proposed').length})` },
          { id: 'in_transit', label: `In Transit (${data.transfers.filter((t) => t.status === 'in_transit').length})` },
          { id: 'completed', label: `Completed (${data.transfers.filter((t) => t.status === 'completed').length})` },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setStatusFilter(tab.id as typeof statusFilter)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition cursor-pointer ${
              statusFilter === tab.id
                ? 'bg-sky-500/20 text-sky-200 border-sky-400/50'
                : 'bg-slate-900/70 text-slate-400 border-slate-800 hover:text-white'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Proposals & Active Transfers List */}
      <div className="space-y-3">
        {visibleTransfers.map((tr) => {
          const fromF = facMap[tr.from_facility_id];
          const toF = facMap[tr.to_facility_id];
          const med = medMap[tr.medicine_id];
          const statusStyle =
            tr.status === 'proposed'
              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-400/40'
              : tr.status === 'in_transit'
                ? 'bg-sky-500/15 text-sky-300 border-sky-400/40'
                : tr.status === 'completed'
                  ? 'bg-indigo-500/15 text-indigo-300 border-indigo-400/40'
                  : 'bg-slate-800 text-slate-400 border-slate-700';

          return (
            <div key={tr.id} className="glass-panel rounded-2xl p-4 md:p-5 space-y-3">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/15 border border-emerald-400/35 flex items-center justify-center text-emerald-300 shrink-0">
                    <ArrowLeftRight className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-extrabold text-white">
                        {med?.display_name} ({med?.generic_name})
                      </span>
                      <span className={`text-[10.5px] uppercase font-bold px-2 py-0.5 rounded-full border ${statusStyle}`}>
                        {tr.status.replace('_', ' ')}
                      </span>
                      {tr.cold_chain_verified && (
                        <span className="text-[10.5px] px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/30 flex items-center gap-1">
                          <Snowflake className="w-3 h-3" /> 2-8°C Verified
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-300 mt-1 flex flex-wrap items-center gap-3 font-mono-num">
                      <span>
                        <strong className="text-emerald-300">{fromF?.code}</strong> →{' '}
                        <strong className="text-rose-300">{toF?.code}</strong>
                      </span>
                      <span>Qty: <strong className="text-white">{tr.quantity} {med?.unit_label}</strong></span>
                      <span>Lot: {tr.lot_number}</span>
                      <span>{tr.distance_km} km ({tr.transit_hours}h)</span>
                      <span>Cost: ${tr.estimated_transfer_cost}</span>
                    </div>
                  </div>
                </div>

                {/* Action Buttons */}
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {tr.status === 'proposed' && (
                    <>
                      <button
                        disabled={busy}
                        onClick={() => onApprove(tr.id, actor)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs transition cursor-pointer disabled:opacity-50"
                      >
                        <Truck className="w-4 h-4" /> Authorize & Dispatch
                      </button>
                      <button
                        disabled={busy}
                        onClick={() => onReject(tr.id, actor)}
                        className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-900 hover:bg-rose-950/50 border border-slate-700 hover:border-rose-500/40 text-slate-300 hover:text-rose-200 text-xs font-semibold transition cursor-pointer"
                      >
                        <XCircle className="w-4 h-4" /> Decline
                      </button>
                    </>
                  )}
                  {tr.status === 'in_transit' && (
                    <button
                      disabled={busy}
                      onClick={() => onComplete(tr.id)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs transition cursor-pointer disabled:opacity-50"
                    >
                      <CheckCircle2 className="w-4 h-4" /> Confirm Arrival & Stock-In
                    </button>
                  )}
                </div>
              </div>

              {/* Impact & Explanation */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 pt-2 border-t border-slate-800/80">
                <div className="lg:col-span-7 space-y-1.5 text-xs">
                  <div className="text-sky-300 font-semibold flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" /> AI Decision Rationale (Confidence {tr.ai_confidence}%)
                  </div>
                  <p className="text-slate-200">{tr.explanation}</p>
                  <ul className="space-y-0.5 text-[11px] text-slate-400 list-disc pl-4">
                    {tr.causal_factors.map((cf, idx) => (
                      <li key={idx}>{cf}</li>
                    ))}
                  </ul>
                </div>

                <div className="lg:col-span-5 grid grid-cols-2 gap-2">
                  {tr.constraint_checks.map((chk) => (
                    <div key={chk.name} className="rounded-xl bg-slate-950/60 border border-slate-800 p-2 text-[11px]">
                      <div className="flex items-center gap-1 font-semibold text-emerald-300">
                        <ShieldCheck className="w-3.5 h-3.5 shrink-0" /> {chk.name}
                      </div>
                      <div className="text-slate-400 mt-0.5">{chk.detail}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          );
        })}

        {visibleTransfers.length === 0 && (
          <div className="glass-panel rounded-2xl p-6 text-center text-xs text-slate-400">
            No transfers in this filter view.
          </div>
        )}
      </div>

      {/* Interactive Custom Transfer Constraint Validator */}
      <div className="glass-panel rounded-2xl p-4 md:p-5 space-y-3">
        <div>
          <h3 className="text-sm font-bold text-white">Custom Transfer Feasibility Validator</h3>
          <p className="text-[11px] text-slate-400">
            Test any custom route (e.g., try cold-chain Oxytocin from Facility D → Facility E to see cold-chain route protection).
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5 text-xs">
          <select
            aria-label="Custom transfer medicine"
            value={customMed}
            onChange={(e) => setCustomMed(e.target.value)}
            className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-white"
          >
            {data.medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.display_name} {m.cold_chain_required ? '(2-8°C)' : ''}
              </option>
            ))}
          </select>
          <select
            aria-label="Custom transfer donor facility"
            value={customFrom}
            onChange={(e) => setCustomFrom(e.target.value)}
            className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-white"
          >
            {data.facilities.map((f) => (
              <option key={f.id} value={f.id}>
                From: {f.code}
              </option>
            ))}
          </select>
          <select
            aria-label="Custom transfer recipient facility"
            value={customTo}
            onChange={(e) => setCustomTo(e.target.value)}
            className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-white"
          >
            {data.facilities.map((f) => (
              <option key={f.id} value={f.id}>
                To: {f.code}
              </option>
            ))}
          </select>
          <input
            type="number"
            aria-label="Custom transfer quantity"
            min={1}
            max={100000}
            value={customQty}
            onChange={(e) => setCustomQty(Number(e.target.value))}
            className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-white font-mono-num"
          />
          <div className="flex gap-1.5">
            <button
              disabled={checking}
              onClick={() => runCustomCheck(false)}
              className="flex-1 px-3 py-2 rounded-xl bg-sky-500/20 hover:bg-sky-500/30 border border-sky-400/40 text-sky-200 font-semibold cursor-pointer"
            >
              Validate
            </button>
            <button
              disabled={checking}
              onClick={() => runCustomCheck(true)}
              className="flex-1 px-3 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold cursor-pointer"
            >
              Dispatch
            </button>
          </div>
        </div>

        {checkResult && (
          <div
            className={`rounded-xl p-3.5 border text-xs space-y-2 ${
              checkResult.feasible
                ? 'bg-emerald-950/30 border-emerald-500/40'
                : 'bg-rose-950/35 border-rose-500/40'
            }`}
          >
            <div className="font-bold text-white flex items-center justify-between">
              <span>
                {checkResult.feasible
                  ? `Feasible Route (${checkResult.transit_hours}h transit · Est. $${checkResult.estimated_cost})`
                  : 'Transfer Blocked by Supply-Chain Constraints'}
              </span>
              <span className="font-mono-num text-slate-300">
                Recipient: {checkResult.recipient_days_before}d → {checkResult.recipient_days_after}d
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {checkResult.checks.map((c) => (
                <div
                  key={c.name}
                  className={`rounded-lg px-2.5 py-1.5 border ${
                    c.passed
                      ? 'bg-slate-950/60 border-emerald-500/30 text-emerald-200'
                      : 'bg-rose-950/60 border-rose-500/40 text-rose-200'
                  }`}
                >
                  <div className="font-semibold">{c.name}</div>
                  <div className="text-[11px] opacity-85">{c.detail}</div>
                </div>
              ))}
            </div>
            {checkResult.warnings.length > 0 && checkResult.checks.length === 0 && (
              <div className="text-rose-200">{checkResult.warnings.join(' · ')}</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
