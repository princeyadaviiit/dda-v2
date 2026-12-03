"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { MarketSnapshot } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";
import { PairSelectorBar } from "./PairSelectorBar";

export function MarketsTab({
  markets,
  allowedSymbols,
  selectedSymbols,
  busyPairs,
  onUpdateSelectedSymbols,
  initialSymbol,
}: {
  markets: MarketSnapshot[];
  allowedSymbols: string[];
  selectedSymbols: string[];
  busyPairs?: boolean;
  onUpdateSelectedSymbols: (symbols: string[]) => void;
  initialSymbol?: string;
}) {
  const selectedSet = new Set(selectedSymbols);
  const [selectedSymbol, setSelectedSymbol] = useState<string>(initialSymbol || allowedSymbols[0] || "EURUSD");
  const [timeframe, setTimeframe] = useState<"H4" | "H1" | "M15">("M15");
  const [bars, setBars] = useState<Array<Record<string, unknown>>>([]);
  const [loadingBars, setLoadingBars] = useState(false);

  useEffect(() => {
    if (initialSymbol) setSelectedSymbol(initialSymbol);
  }, [initialSymbol]);

  useEffect(() => {
    let active = true;
    setLoadingBars(true);
    api
      .getMarketOhlcv(selectedSymbol, timeframe, 40)
      .then((res) => {
        if (active) setBars(res.bars || []);
      })
      .catch(() => {
        if (active) setBars([]);
      })
      .finally(() => {
        if (active) setLoadingBars(false);
      });
    return () => {
      active = false;
    };
  }, [selectedSymbol, timeframe, markets]);

  const activeSnap = markets.find((m) => m.symbol === selectedSymbol);

  return (
    <div className="space-y-4">
      <PairSelectorBar
        allowedSymbols={allowedSymbols}
        selectedSymbols={selectedSymbols}
        busy={busyPairs}
        onUpdate={onUpdateSelectedSymbols}
      />

      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">
            Live TradingView Market Analysis Matrix (ICT + Momentum + MACD)
          </h2>
          <span className="font-mono text-[11px] text-slate-500">
            Timeframes: H4 Context • H1 Structure • M15 Execution Trigger
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 font-mono text-[11px] text-slate-600">
                <th className="px-2 py-1.5">Analyze</th>
                <th className="px-2 py-1.5">Instrument</th>
                <th className="px-2 py-1.5">TV Feed</th>
                <th className="px-2 py-1.5">Last</th>
                <th className="px-2 py-1.5">ATR(14)</th>
                <th className="px-2 py-1.5">RSI(14)</th>
                <th className="px-2 py-1.5">MACD Line / Sig</th>
                <th className="px-2 py-1.5">HTF Bias / H1 / M15</th>
                <th className="px-2 py-1.5">ICT Zones</th>
                <th className="px-2 py-1.5">Setup</th>
                <th className="px-2 py-1.5">Updated UTC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-[11px]">
              {allowedSymbols.map((sym) => {
                const m = markets.find((x) => x.symbol === sym);
                const selected = sym === selectedSymbol;
                const isAnalyzed = selectedSet.has(sym);
                return (
                  <tr
                    key={sym}
                    onClick={() => setSelectedSymbol(sym)}
                    className={`cursor-pointer ${selected ? "bg-slate-100" : "hover:bg-slate-50"} ${
                      isAnalyzed ? "" : "opacity-55"
                    }`}
                  >
                    <td className="px-2 py-1.5" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={isAnalyzed}
                        disabled={busyPairs}
                        aria-label={`Analyze ${sym}`}
                        onChange={() => {
                          const next = isAnalyzed
                            ? selectedSymbols.filter((s) => s !== sym)
                            : allowedSymbols.filter((s) => s === sym || selectedSet.has(s));
                          onUpdateSelectedSymbols(next);
                        }}
                        className="h-3.5 w-3.5 cursor-pointer accent-slate-900"
                      />
                    </td>
                    <td className="px-2 py-1.5 font-semibold text-slate-900">{sym}</td>
                    <td className="px-2 py-1.5 text-slate-500">{m?.chart_symbol || "—"}</td>
                    <td className="px-2 py-1.5 tabular-nums text-slate-900">
                      {m ? m.last_price.toFixed(sym === "USDJPY" || sym === "XAUUSD" ? 3 : 5) : "—"}
                    </td>
                    <td className="px-2 py-1.5 tabular-nums text-slate-700">{m ? m.atr_14.toFixed(5) : "—"}</td>
                    <td className="px-2 py-1.5 tabular-nums text-slate-700">{m ? m.rsi_14.toFixed(1) : "—"}</td>
                    <td className="px-2 py-1.5 tabular-nums text-slate-700">
                      {m ? `${m.macd_line.toFixed(5)} / ${m.macd_signal.toFixed(5)}` : "—"}
                    </td>
                    <td className="px-2 py-1.5">
                      <span className="text-slate-700">
                        {m ? `${m.h4_trend} / ${m.h1_trend} / ${m.m15_trend}` : "—"}
                      </span>
                    </td>
                    <td className="px-2 py-1.5 text-slate-600">
                      {m ? `FVG:${m.analysis?.fvg_count ?? 0} OB:${m.analysis?.ob_count ?? 0}` : "—"}
                    </td>
                    <td className="px-2 py-1.5">
                      <StatusBadge label={m?.analysis?.direction || "NO_TRADE"} />
                    </td>
                    <td className="px-2 py-1.5 text-slate-400">{m?.updated_at || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Selected Instrument Inspector */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded border border-slate-200 bg-white p-4 lg:col-span-5">
          <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-semibold text-slate-900">
              ICT Structure Breakdown — {selectedSymbol}
            </h3>
            <StatusBadge label={activeSnap?.data_quality || "WAITING"} />
          </div>
          {!activeSnap ? (
            <p className="font-mono text-xs text-slate-500">
              No snapshot persisted yet for {selectedSymbol}.
            </p>
          ) : (
            <div className="space-y-2 font-mono text-[11px] text-slate-700">
              <div>
                <span className="text-slate-500">Session / Scout:</span>{" "}
                {activeSnap.analysis?.session || "—"} (score {activeSnap.analysis?.scout_score ?? "—"})
              </div>
              <div>
                <span className="text-slate-500">BOS Events:</span>{" "}
                {activeSnap.analysis?.bos?.length ? activeSnap.analysis.bos.join(", ") : "None"}
              </div>
              <div>
                <span className="text-slate-500">CHoCH Events:</span>{" "}
                {activeSnap.analysis?.choch?.length ? activeSnap.analysis.choch.join(", ") : "None"}
              </div>
              <div>
                <span className="text-slate-500">Liquidity Sweeps:</span>{" "}
                {activeSnap.analysis?.sweeps?.length ? activeSnap.analysis.sweeps.join(", ") : "None"}
              </div>
              <div>
                <span className="text-slate-500">OTE Zone (0.618-0.786):</span>{" "}
                {activeSnap.analysis?.ote_zone
                  ? `Bull [${activeSnap.analysis.ote_zone.bull_ote_low}..${activeSnap.analysis.ote_zone.bull_ote_high}] | Bear [${activeSnap.analysis.ote_zone.bear_ote_low}..${activeSnap.analysis.ote_zone.bear_ote_high}]`
                  : "—"}
              </div>
              <div>
                <span className="text-slate-500">Setup Candidate:</span>{" "}
                {activeSnap.analysis?.setup_type || "none"} (R:R {activeSnap.analysis?.risk_reward ?? "—"})
              </div>
            </div>
          )}
        </div>

        <div className="rounded border border-slate-200 bg-white p-4 lg:col-span-7">
          <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Normalized OHLC Bars — {selectedSymbol} ({timeframe})
            </h3>
            <div className="flex gap-1">
              {(["H4", "H1", "M15"] as const).map((tf) => (
                <button
                  key={tf}
                  type="button"
                  onClick={() => setTimeframe(tf)}
                  className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                    timeframe === tf
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {tf}
                </button>
              ))}
            </div>
          </div>

          {loadingBars ? (
            <div className="py-4 font-mono text-xs text-slate-500">Loading verified bars...</div>
          ) : bars.length === 0 ? (
            <div className="py-4 font-mono text-xs text-slate-500">No bars stored yet for {selectedSymbol} {timeframe}.</div>
          ) : (
            <div className="max-h-72 overflow-y-auto">
              <table className="w-full border-collapse text-left font-mono text-[11px]">
                <thead className="sticky top-0 bg-slate-50 text-slate-600">
                  <tr className="border-b border-slate-200">
                    <th className="px-2 py-1">Open UTC</th>
                    <th className="px-2 py-1">Open</th>
                    <th className="px-2 py-1">High</th>
                    <th className="px-2 py-1">Low</th>
                    <th className="px-2 py-1">Close</th>
                    <th className="px-2 py-1">Vol</th>
                    <th className="px-2 py-1">Closed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {[...bars].reverse().slice(0, 20).map((b, idx) => (
                    <tr key={idx}>
                      <td className="px-2 py-1 text-slate-500">{String(b.open_time)}</td>
                      <td className="px-2 py-1">{String(b.open)}</td>
                      <td className="px-2 py-1">{String(b.high)}</td>
                      <td className="px-2 py-1">{String(b.low)}</td>
                      <td className="px-2 py-1 font-medium text-slate-900">{String(b.close)}</td>
                      <td className="px-2 py-1 text-slate-500">{String(b.tick_volume)}</td>
                      <td className="px-2 py-1">{b.is_closed ? "YES" : "LIVE"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
