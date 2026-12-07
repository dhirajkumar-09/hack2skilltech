import React, { useState } from 'react';
import { X, Bot, Send, Sparkles, ArrowUpRight } from 'lucide-react';
import { api } from '../api/client';
import type { NavTab } from '../types/supply';

interface CopilotDrawerProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  highlights?: string[];
  suggestedRoute?: string;
}

const PRESET_PROMPTS = [
  'Why is Facility A at risk for Medicine X?',
  'Which batches will expire before being consumed?',
  'Summarize active transfer plans',
  'What medicines need procurement right now?',
];

export const CopilotDrawer: React.FC<CopilotDrawerProps> = ({ open, onClose, onNavigate }) => {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      text: 'Hello! I am the **MedSupply AI Decision Copilot**, connected directly to your live inventory batches, FEFO expiry projections, and route constraints. Ask me about any facility, medicine, shortage risk, or transfer plan.',
      highlights: ['Live Engine Grounded', '24 Medicines Tracked'],
    },
  ]);

  if (!open) return null;

  const sendQuery = async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setLoading(true);
    try {
      const res = await api.askCopilot(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          highlights: res.highlights,
          suggestedRoute: res.suggested_route,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Unable to reach AI intelligence backend right now.' },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const renderFormatted = (text: string) => {
    return text.split('\n').map((line, i) => {
      const html = line
        .replace(/\*\*(.*?)\*\*/g, '<strong class="text-white font-semibold">$1</strong>')
        .replace(/`(.*?)`/g, '<code class="px-1.5 py-0.5 rounded bg-slate-800 text-sky-300 font-mono-num">$1</code>');
      return <p key={i} className="leading-relaxed mb-1 last:mb-0" dangerouslySetInnerHTML={{ __html: html }} />;
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/60 backdrop-blur-xs">
      <div className="w-full max-w-md h-full bg-[#071123] border-l border-sky-400/25 flex flex-col shadow-2xl">
        {/* Header */}
        <div className="px-5 py-4 border-b border-sky-400/15 flex items-center justify-between bg-slate-900/70">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-sky-500/20 border border-sky-400/35 flex items-center justify-center text-sky-300">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white flex items-center gap-1.5">
                AI Decision Copilot <Sparkles className="w-3.5 h-3.5 text-amber-300" />
              </div>
              <div className="text-[11px] text-slate-400">Explainable supply-chain reasoning</div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Preset Quick Chips */}
        <div className="px-4 py-2.5 border-b border-slate-800/80 flex flex-wrap gap-1.5 bg-slate-950/40">
          {PRESET_PROMPTS.map((q) => (
            <button
              key={q}
              onClick={() => sendQuery(q)}
              className="text-[11px] px-2.5 py-1 rounded-full bg-slate-900 hover:bg-sky-500/20 border border-slate-700 hover:border-sky-400/40 text-sky-200 transition cursor-pointer"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-xs ${
                  m.role === 'user'
                    ? 'bg-sky-600/30 border border-sky-400/40 text-white'
                    : 'bg-slate-900/90 border border-slate-700/80 text-slate-300'
                }`}
              >
                {renderFormatted(m.text)}
                {m.highlights && m.highlights.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mt-2 pt-2 border-t border-slate-800">
                    {m.highlights.map((h) => (
                      <span
                        key={h}
                        className="text-[10px] font-mono-num px-2 py-0.5 rounded-md bg-sky-500/15 text-sky-300 border border-sky-400/20"
                      >
                        {h}
                      </span>
                    ))}
                    {m.suggestedRoute && (
                      <button
                        onClick={() => {
                          const target = m.suggestedRoute!.replace('/', '') as NavTab;
                          onNavigate(target || 'dashboard');
                          onClose();
                        }}
                        className="text-[10px] px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-400/30 flex items-center gap-0.5 cursor-pointer hover:bg-emerald-500/25"
                      >
                        Open View <ArrowUpRight className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && <div className="text-xs text-sky-300 animate-pulse">Analyzing supply network...</div>}
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery(input);
          }}
          className="p-3 border-t border-sky-400/15 bg-slate-900/60 flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about Medicine X, Facility B, expiry..."
            className="flex-1 bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-400"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="p-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 disabled:opacity-40 transition cursor-pointer"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
};
