"use client";

import React from "react";
import { RefreshCw, Pause, Play, ShieldAlert, Power } from "lucide-react";
import type { OverviewResponse } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

interface TopBarProps {
  data: OverviewResponse | null;
  busyAction: string | null;
  wsConnected: boolean;
  onScan: () => void;
  onTogglePause: () => void;
  onToggleKillSwitch: () => void;
  onToggleSystemActive: () => void;
}

export function TopBar({
  data,
  busyAction,
  wsConnected,
  onScan,
  onTogglePause,
  onToggleKillSwitch,
  onToggleSystemActive,
}: TopBarProps) {
  const health = data?.health;
  const freshness = health?.data_freshness;
  const systemActive = data?.system_active ?? false;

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
              {!systemActive && (
                <span className="animate-pulse rounded border border-amber-400 bg-amber-500 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                  SYSTEM INACTIVE
                </span>
              )}
              {data?.kill_switch_active && (
                <span className="animate-pulse rounded border border-red-400 bg-red-600 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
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
            <span className="text-slate-500">AGY Engine:</span>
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
            onClick={onToggleSystemActive}
            disabled={busyAction === "system"}
            className={`inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-semibold transition-all disabled:opacity-50 ${
              systemActive
                ? "border-red-500 bg-red-500 text-white shadow-md shadow-red-500/30 hover:bg-red-600 hover:shadow-lg hover:shadow-red-500/40"
                : "border-green-500 bg-green-500 text-white shadow-md shadow-green-500/30 hover:bg-green-600 hover:shadow-lg hover:shadow-green-500/40 animate-pulse"
            }`}
          >
            <Power className="h-4 w-4" />
            {systemActive ? "STOP SYSTEM" : "START SYSTEM"}
          </button>

          <button
            type="button"
            onClick={onScan}
            disabled={busyAction === "scan" || Boolean(data?.pipeline.running) || !systemActive}
            className="inline-flex items-center gap-1.5 rounded border border-slate-900 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white transition-all hover:bg-slate-800 hover:shadow-md disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${data?.pipeline.running ? "animate-spin" : ""}`} />
            {data?.pipeline.running ? "Scanning..." : "Run Scan"}
          </button>

          <button
            type="button"
            onClick={onTogglePause}
            disabled={busyAction === "pause"}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition-all hover:bg-slate-50 hover:shadow-sm disabled:opacity-50"
          >
            {data?.paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {data?.paused ? "Resume" : "Pause"}
          </button>

          <button
            type="button"
            onClick={onToggleKillSwitch}
            disabled={busyAction === "kill"}
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-medium transition-all disabled:opacity-50 ${
              data?.kill_switch_active
                ? "border-red-600 bg-red-600 text-white shadow-md shadow-red-600/30 hover:bg-red-700 hover:shadow-lg"
                : "border-red-300 bg-white text-red-700 hover:bg-red-50 hover:shadow-sm"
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
