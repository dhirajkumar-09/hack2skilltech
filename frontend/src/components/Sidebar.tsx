import React from 'react';
import {
  LayoutDashboard,
  Boxes,
  TrendingUp,
  ArrowLeftRight,
  ShoppingCart,
  FileBarChart2,
  Settings,
  Sparkles,
  FastForward,
  Bot,
} from 'lucide-react';
import type { NavTab } from '../types/supply';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  currentDay: number;
  scenarioName: string;
  transferCount: number;
  poCount: number;
  onAdvanceDay: () => void;
  onOpenCopilot: () => void;
  busy: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  currentDay,
  scenarioName,
  transferCount,
  poCount,
  onAdvanceDay,
  onOpenCopilot,
  busy,
}) => {
  const navItems: { id: NavTab; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'inventory', label: 'Inventory', icon: <Boxes className="w-4 h-4" /> },
    { id: 'predictions', label: 'Predictions', icon: <TrendingUp className="w-4 h-4" /> },
    {
      id: 'redistribution',
      label: 'Redistribution',
      icon: <ArrowLeftRight className="w-4 h-4" />,
      badge: transferCount > 0 ? transferCount : undefined,
    },
    {
      id: 'procurement',
      label: 'Procurement',
      icon: <ShoppingCart className="w-4 h-4" />,
      badge: poCount > 0 ? poCount : undefined,
    },
    { id: 'reports', label: 'Reports', icon: <FileBarChart2 className="w-4 h-4" /> },
    { id: 'settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
  ];

  return (
    <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-sky-400/15 bg-[#071123]/95 backdrop-blur-xl flex flex-col justify-between lg:h-screen lg:sticky lg:top-0 lg:overflow-y-auto">
      <div>
        {/* Brand Header */}
        <div className="px-4 lg:px-5 py-3.5 lg:pt-6 lg:pb-5 border-b border-sky-400/10 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="relative w-10 h-10 lg:w-11 lg:h-11 rounded-xl bg-gradient-to-br from-sky-500/30 to-cyan-500/10 border border-sky-400/40 flex items-center justify-center shadow-[0_0_24px_rgba(56,189,248,0.28)] shrink-0">
              <svg viewBox="0 0 36 36" className="w-6 h-6 lg:w-7 lg:h-7" fill="none">
                <path
                  d="M14 5h8v9h9v8h-9v9h-8v-9H5v-8h9V5z"
                  fill="url(#crossGrad)"
                  stroke="#7dd3fc"
                  strokeWidth="1.2"
                />
                <path
                  d="M6 18h6l2.5-5 3.5 10 3-6.5 2 1.5h7"
                  stroke="#041024"
                  strokeWidth="2.1"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <defs>
                  <linearGradient id="crossGrad" x1="5" y1="5" x2="31" y2="31">
                    <stop stopColor="#38bdf8" />
                    <stop offset="1" stopColor="#0284c7" />
                  </linearGradient>
                </defs>
              </svg>
            </div>
            <div>
              <div className="text-[10px] lg:text-[11px] uppercase tracking-widest text-sky-400 font-semibold">Project</div>
              <div className="text-base lg:text-lg font-extrabold tracking-tight text-white leading-tight font-display">
                MedSupply
              </div>
              <div className="text-[10.5px] lg:text-[11px] text-sky-200/65 tracking-wide">Predict • Plan • Prevent</div>
            </div>
          </div>

          {/* Mobile / Tablet Quick Controls */}
          <div className="flex lg:hidden items-center gap-2">
            <span className="text-[11px] font-mono-num px-2 py-1 rounded-md bg-sky-500/15 text-sky-300 border border-sky-400/25">
              Day {currentDay}
            </span>
            <button
              type="button"
              onClick={onAdvanceDay}
              disabled={busy}
              aria-label="Advance simulation by 1 day"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-sky-500/15 text-sky-200 border border-sky-400/30 text-[11px] font-semibold cursor-pointer"
            >
              <FastForward className="w-3 h-3" aria-hidden="true" /> +1d
            </button>
            <button
              type="button"
              onClick={onOpenCopilot}
              aria-label="Open AI Supply Copilot"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-500/25 text-white border border-sky-400/35 text-[11px] font-semibold cursor-pointer"
            >
              <Bot className="w-3.5 h-3.5 text-sky-300" aria-hidden="true" /> AI
            </button>
          </div>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Primary navigation" className="p-2 lg:p-3 flex lg:flex-col gap-1 overflow-x-auto lg:overflow-visible">
          {navItems.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => onSelectTab(item.id)}
                className={`shrink-0 lg:w-full flex items-center justify-between gap-2 px-3 lg:px-3.5 py-2 lg:py-2.5 rounded-xl text-xs lg:text-sm font-medium transition-all cursor-pointer ${
                  active
                    ? 'bg-gradient-to-r from-sky-500/25 via-sky-500/15 to-transparent text-white border border-sky-400/35 shadow-[0_6px_20px_-6px_rgba(14,165,233,0.45)]'
                    : 'text-slate-300/80 hover:text-white hover:bg-slate-800/50 border border-transparent'
                }`}
              >
                <span className="flex items-center gap-2 lg:gap-3">
                  <span className={active ? 'text-sky-400' : 'text-slate-400'}>{item.icon}</span>
                  <span>{item.label}</span>
                </span>
                {item.badge !== undefined && (
                  <span
                    className={`text-[10.5px] lg:text-[11px] font-mono-num px-1.5 lg:px-2 py-0.5 rounded-full font-semibold ${
                      active
                        ? 'bg-sky-400/25 text-sky-200 border border-sky-400/40'
                        : 'bg-slate-800 text-sky-300 border border-slate-700'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom Simulation Status & Copilot Card (Desktop) */}
      <div className="hidden lg:block p-3.5 space-y-2.5 border-t border-sky-400/10">
        <div className="rounded-xl bg-slate-900/75 border border-sky-400/15 p-3">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Simulation Clock
            </span>
            <span className="text-xs font-mono-num px-2 py-0.5 rounded-md bg-sky-500/15 text-sky-300 border border-sky-400/25">
              Day {currentDay}
            </span>
          </div>
          <p className="text-[11px] text-slate-400 line-clamp-2 mb-2.5" title={scenarioName}>
            {scenarioName}
          </p>
          <button
            onClick={onAdvanceDay}
            disabled={busy}
            className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-200 border border-sky-400/30 text-xs font-semibold transition cursor-pointer disabled:opacity-50"
          >
            <FastForward className="w-3.5 h-3.5" />
            Advance +1 Day
          </button>
        </div>

        <button
          onClick={onOpenCopilot}
          className="w-full flex items-center justify-center gap-2 px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-500/30 via-sky-500/25 to-emerald-500/20 hover:from-indigo-500/40 hover:to-emerald-500/30 text-white border border-sky-400/35 text-xs font-semibold shadow-lg transition cursor-pointer"
        >
          <Bot className="w-4 h-4 text-sky-300" />
          <span>Ask AI Supply Copilot</span>
          <Sparkles className="w-3.5 h-3.5 text-amber-300" />
        </button>
      </div>
    </aside>
  );
};
