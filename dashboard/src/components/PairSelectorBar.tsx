"use client";

import React from "react";
import { Check } from "lucide-react";

interface PairSelectorBarProps {
  allowedSymbols: string[];
  selectedSymbols: string[];
  busy?: boolean;
  onUpdate: (symbols: string[]) => void;
}

export function PairSelectorBar({
  allowedSymbols,
  selectedSymbols,
  busy = false,
  onUpdate,
}: PairSelectorBarProps) {
  const selectedSet = new Set(selectedSymbols);
  const allSelected = allowedSymbols.length > 0 && selectedSymbols.length === allowedSymbols.length;
  const noneSelected = selectedSymbols.length === 0;

  const toggleSymbol = (sym: string) => {
    const next = selectedSet.has(sym)
      ? selectedSymbols.filter((s) => s !== sym)
      : allowedSymbols.filter((s) => s === sym || selectedSet.has(s));
    onUpdate(next);
  };

  return (
    <div className="rounded border border-slate-200 bg-white p-3">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
        <div>
          <span className="text-xs font-semibold text-slate-900">
            Analysis Pair Selection ({selectedSymbols.length}/{allowedSymbols.length} Active)
          </span>
          <p className="font-mono text-[10px] text-slate-500">
            Select or deselect configured pairs. Orchestrator scans and analyzes only the checked pairs.
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={busy || allSelected}
            onClick={() => onUpdate(allowedSymbols)}
            className="rounded border border-slate-300 bg-white px-2.5 py-1 font-mono text-[11px] font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          >
            Select All
          </button>
          <button
            type="button"
            disabled={busy || noneSelected}
            onClick={() => onUpdate([])}
            className="rounded border border-slate-300 bg-white px-2.5 py-1 font-mono text-[11px] font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          >
            Deselect All
          </button>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap gap-1.5">
        {allowedSymbols.map((sym) => {
          const active = selectedSet.has(sym);
          return (
            <button
              key={sym}
              type="button"
              role="checkbox"
              aria-checked={active}
              disabled={busy}
              onClick={() => toggleSymbol(sym)}
              className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 font-mono text-xs font-medium transition-colors disabled:opacity-50 ${
                active
                  ? "border-slate-900 bg-slate-900 text-white hover:bg-slate-800"
                  : "border-slate-200 bg-slate-50 text-slate-500 hover:border-slate-300 hover:bg-white hover:text-slate-700"
              }`}
            >
              <span
                className={`inline-flex h-3.5 w-3.5 items-center justify-center rounded-sm border ${
                  active ? "border-white bg-white text-slate-900" : "border-slate-300 bg-white"
                }`}
              >
                {active && <Check className="h-2.5 w-2.5 stroke-[3]" />}
              </span>
              {sym}
            </button>
          );
        })}
      </div>
    </div>
  );
}
