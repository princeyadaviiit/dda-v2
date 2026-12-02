"use client";

import React from "react";
import type { OverviewResponse } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";
import { OrchestrationFlowchart } from "./OrchestrationFlowchart";

export function OverviewTab({
  data,
  onSelectSymbol,
}: {
  data: OverviewResponse;
  onSelectSymbol: (sym: string) => void;
}) {
  const { health, markets, signals, events, pipeline, config } = data;
  const activeSignals = signals.filter((s) => s.status === "ACTIVE").length;
  const rejectedSignals = signals.filter((s) => s.status === "REJECTED").length;

  return (
    <div className="space-y-4">
      {/* Compact KPI Row */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded border border-slate-200 bg-white p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">System Health</span>
            <StatusBadge label={health.overall_status} />
          </div>
          <div className="mt-2 font-mono text-sm font-semibold text-slate-900">
            CDP {health.cdp_connected ? "127.0.0.1:9222 OK" : "OFFLINE"}
          </div>
          <div className="mt-1 font-mono text-[11px] text-slate-500">
            TV MCP: {health.tradingview_mcp.tool_count} tools • DevTools:{" "}
            {health.chrome_devtools_mcp.tool_count} tools
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-white p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Antigravity Thinking Engine</span>
            <StatusBadge label={health.antigravity_cli.status} />
          </div>
          <div className="mt-2 font-mono text-sm font-semibold text-slate-900">
            {health.antigravity_cli.cli_available
              ? `${health.antigravity_cli.model}`
              : "CLI UNAVAILABLE"}
          </div>
          <div className="mt-1 truncate font-mono text-[11px] text-slate-500">
            agy {health.antigravity_cli.cli_version || "—"} • Calls:{" "}
            {health.antigravity_cli.calls_last_hour}/{health.antigravity_cli.max_calls_per_hour}/hr
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-white p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Signal & Audit Summary</span>
            <StatusBadge label="SIGNAL_ONLY" />
          </div>
          <div className="mt-2 font-mono text-sm font-semibold text-slate-900">
            {activeSignals} Active / {signals.length} Total Evaluations
          </div>
          <div className="mt-1 font-mono text-[11px] text-slate-500">
            Rejected/Vetoed: {rejectedSignals} • No Trade:{" "}
            {signals.length - activeSignals - rejectedSignals}
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-white p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Data Freshness & Telegram</span>
            <StatusBadge label={health.telegram.status} />
          </div>
          <div className="mt-2 font-mono text-sm font-semibold text-slate-900">
            {health.data_freshness.tracked_symbols}/{health.data_freshness.expected_symbols} Pairs Loaded
          </div>
          <div className="mt-1 font-mono text-[11px] text-slate-500">
            Updated: {health.data_freshness.last_update_utc || "No scans completed yet"}
          </div>
        </div>
      </div>

      {/* Live Orchestration Flowchart */}
      <OrchestrationFlowchart pipeline={pipeline} />

      {/* 8-Instrument Market Table + Latest Signals */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded border border-slate-200 bg-white p-4 lg:col-span-7">
          <div className="mb-2.5 flex items-center justify-between border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">
              Configured Instruments (4H / 1H / 15M)
            </h2>
            <span className="font-mono text-[11px] text-slate-500">
              {config.allowed_symbols.length} Allowlisted
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 font-mono text-[11px] text-slate-600">
                  <th className="px-2 py-1.5">Symbol</th>
                  <th className="px-2 py-1.5">Last Price</th>
                  <th className="px-2 py-1.5">H4</th>
                  <th className="px-2 py-1.5">H1</th>
                  <th className="px-2 py-1.5">M15</th>
                  <th className="px-2 py-1.5">MACD</th>
                  <th className="px-2 py-1.5">RSI(14)</th>
                  <th className="px-2 py-1.5">Quality</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-[11px]">
                {config.allowed_symbols.map((sym) => {
                  const snap = markets.find((m) => m.symbol === sym);
                  return (
                    <tr
                      key={sym}
                      onClick={() => onSelectSymbol(sym)}
                      className="cursor-pointer hover:bg-slate-50"
                    >
                      <td className="px-2 py-1.5 font-semibold text-slate-900">
                        {sym}
                        <span className="ml-1 text-[10px] font-normal text-slate-400">
                          {snap?.exchange || ""}
                        </span>
                      </td>
                      <td className="px-2 py-1.5 tabular-nums text-slate-900">
                        {snap ? snap.last_price.toFixed(sym === "USDJPY" || sym === "XAUUSD" ? 3 : 5) : "—"}
                      </td>
                      <td className="px-2 py-1.5">
                        <StatusBadge label={snap?.h4_trend || "IDLE"} />
                      </td>
                      <td className="px-2 py-1.5">
                        <StatusBadge label={snap?.h1_trend || "IDLE"} />
                      </td>
                      <td className="px-2 py-1.5">
                        <StatusBadge label={snap?.m15_trend || "IDLE"} />
                      </td>
                      <td className="px-2 py-1.5 tabular-nums text-slate-700">
                        {snap ? snap.macd_hist.toFixed(5) : "—"}
                      </td>
                      <td className="px-2 py-1.5 tabular-nums text-slate-700">
                        {snap ? snap.rsi_14.toFixed(1) : "—"}
                      </td>
                      <td className="px-2 py-1.5">
                        <StatusBadge label={snap?.data_quality || "WAITING"} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-white p-4 lg:col-span-5">
          <div className="mb-2.5 flex items-center justify-between border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Recent Signal Evaluations</h2>
            <span className="font-mono text-[11px] text-slate-500">Latest 6</span>
          </div>
          {signals.length === 0 ? (
            <div className="rounded border border-slate-100 bg-slate-50 p-4 font-mono text-xs text-slate-500">
              No signal evaluations recorded yet. Run a scan or wait for the 15-minute cycle.
            </div>
          ) : (
            <div className="space-y-2">
              {signals.slice(0, 6).map((sig) => (
                <div
                  key={sig.signal_id}
                  className="rounded border border-slate-200 bg-white p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-mono">
                      <span className="font-semibold text-slate-900">{sig.symbol}</span>
                      <StatusBadge label={sig.action} />
                      <StatusBadge label={sig.status} />
                    </div>
                    <span className="font-mono text-[11px] text-slate-500">
                      Score {sig.confluence_score}/100 ({sig.five_factor_score}/5)
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-600">{sig.reasoning}</p>
                  <div className="mt-1 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] text-slate-400">
                    <span>
                      R:R: {sig.planned_rr ?? "—"} • {sig.setup_type}
                    </span>
                    <span>{sig.created_at}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* System Logs Snapshot */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-1.5">
          <h2 className="text-sm font-semibold text-slate-900">System Journal & Error Feed</h2>
          <span className="font-mono text-[11px] text-slate-500">Latest {Math.min(events.length, 8)}</span>
        </div>
        <div className="space-y-1 font-mono text-[11px]">
          {events.slice(0, 8).map((ev) => (
            <div
              key={ev.id}
              className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-50 py-1"
            >
              <div className="flex items-baseline gap-2">
                <StatusBadge label={ev.level} />
                <span className="font-semibold text-slate-700">[{ev.module}]</span>
                <span className="text-slate-800">{ev.message}</span>
              </div>
              <span className="text-[10px] text-slate-400">{ev.created_at}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
