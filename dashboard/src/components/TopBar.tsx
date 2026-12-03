"use client";

import React from "react";
import { RefreshCw, Pause, Play, ShieldAlert } from "lucide-react";
import type { OverviewResponse } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

interface TopBarProps {
  data: OverviewResponse | null;
  busyAction: string | null;
  wsConnected: boolean;
  onScan: () => void;
  onTogglePause: () => void;
  onToggleKillSwitch: () => void;
}

export function TopBar({
  data,
  busyAction,
  wsConnected,
  onScan,
  onTogglePause,
  onToggleKillSwitch,
}: TopBarProps) {
  const health = data?.health;
  const freshness = health?.data_freshness;

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-semibold tracking-tight text-slate-900">
                DDA AGENT TERMINAL
              </h1>
              <span className="rounded border border-slate-900 bg-slate-900 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                SIGNAL-ONLY • NO EXECUTION
              </span>
              {data?.kill_switch_active && (
                <span className="rounded border border-red-400 bg-red-600 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                  KILL SWITCH ACTIVE
                </span>
              )}
            </div>
            <p className="mt-0.5 font-mono text-[11px] text-slate-500">
              {data?.selected_symbols?.length ?? data?.config.allowed_symbols.length ?? 8}/
              {data?.config.allowed_symbols.length ?? 8} Pairs Selected (4H / 1H / 15M) • Last Sync:{" "}
              {data?.timestamp_utc || "—"} • Stream: {wsConnected ? "WS LIVE" : "POLLING"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px]">
            <span className="text-slate-500">TV MCP:</span>
            <StatusBadge label={health?.tradingview_mcp.status || "UNKNOWN"} />
            <span className="text-slate-300">|</span>
            <span className="text-slate-500">DevTools:</span>
            <StatusBadge label={health?.chrome_devtools_mcp.status || "UNKNOWN"} />
            <span className="text-slate-300">|</span>
            <span className="text-slate-500">Thinking Engine:</span>
            <StatusBadge label={health?.antigravity_cli.status || "UNAVAILABLE"} />
            <span className="text-slate-300">|</span>
            <span className="text-slate-500">TG:</span>
            <StatusBadge label={health?.telegram.status || "UNCONFIGURED"} />
            <span className="text-slate-300">|</span>
            <span className="font-mono text-slate-600">
              Data: {freshness?.tracked_symbols ?? 0}/{freshness?.expected_symbols ?? 8}
            </span>
          </div>

          <button
            type="button"
            onClick={onScan}
            disabled={busyAction === "scan" || Boolean(data?.pipeline.running)}
            className="inline-flex items-center gap-1.5 rounded border border-slate-900 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${data?.pipeline.running ? "animate-spin" : ""}`} />
            {data?.pipeline.running ? "Scanning..." : "Run Scan"}
          </button>

          <button
            type="button"
            onClick={onTogglePause}
            disabled={busyAction === "pause"}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {data?.paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {data?.paused ? "Resume" : "Pause"}
          </button>

          <button
            type="button"
            onClick={onToggleKillSwitch}
            disabled={busyAction === "kill"}
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-medium disabled:opacity-50 ${
              data?.kill_switch_active
                ? "border-red-600 bg-red-600 text-white hover:bg-red-700"
                : "border-red-300 bg-white text-red-700 hover:bg-red-50"
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            {data?.kill_switch_active ? "Reset Kill" : "Kill Switch"}
          </button>
        </div>
      </div>
    </header>
  );
}
