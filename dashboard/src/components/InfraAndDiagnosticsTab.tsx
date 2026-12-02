"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { SystemHealth } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

export function InfraAndDiagnosticsTab({ health }: { health: SystemHealth }) {
  const [aiJobs, setAiJobs] = useState<Array<Record<string, unknown>>>([]);
  const [diagnostics, setDiagnostics] = useState<Record<string, unknown>>({});

  useEffect(() => {
    api
      .getAiWorker()
      .then((res) => setAiJobs(res.jobs || []))
      .catch(() => {});
    api
      .getMcpStatus()
      .then((res) => setDiagnostics(res.chrome_diagnostics || {}))
      .catch(() => {});
  }, [health.checked_at_utc]);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* TradingView MCP */}
        <div className="rounded border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-semibold text-slate-900">TradingView MCP</h3>
            <StatusBadge label={health.tradingview_mcp.status} />
          </div>
          <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-700">
            <div>Configured: {String(health.tradingview_mcp.configured)}</div>
            <div>CDP Endpoint: {health.cdp_url} ({health.cdp_connected ? "ONLINE" : "OFFLINE"})</div>
            <div>Discovered Tools: {health.tradingview_mcp.tool_count}</div>
            <div>Last Checked: {health.tradingview_mcp.last_checked_utc}</div>
            {health.tradingview_mcp.last_error && (
              <div className="rounded border border-red-200 bg-red-50 p-1.5 text-red-700">
                Error: {health.tradingview_mcp.last_error}
              </div>
            )}
            <div className="pt-1 text-[10px] text-slate-500">
              Sample tools: {health.tradingview_mcp.tools.slice(0, 12).join(", ") || "—"}
            </div>
          </div>
        </div>

        {/* Chrome DevTools MCP */}
        <div className="rounded border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-semibold text-slate-900">Chrome DevTools MCP</h3>
            <StatusBadge label={health.chrome_devtools_mcp.status} />
          </div>
          <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-700">
            <div>Configured: {String(health.chrome_devtools_mcp.configured)}</div>
            <div>Discovered Tools: {health.chrome_devtools_mcp.tool_count}</div>
            <div>Last Checked: {health.chrome_devtools_mcp.last_checked_utc}</div>
            {health.chrome_devtools_mcp.last_error && (
              <div className="rounded border border-amber-200 bg-amber-50 p-1.5 text-amber-800">
                Note: {health.chrome_devtools_mcp.last_error}
              </div>
            )}
            {typeof diagnostics.pages === "string" && (
              <div className="rounded border border-slate-200 bg-slate-50 p-1.5 text-[10px] text-slate-700">
                {diagnostics.pages}
              </div>
            )}
          </div>
        </div>

        {/* Antigravity CLI Thinking Engine */}
        <div className="rounded border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-semibold text-slate-900">Antigravity CLI Thinking Engine</h3>
            <StatusBadge label={health.antigravity_cli.status} />
          </div>
          <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-700">
            <div>CLI Version: {health.antigravity_cli.cli_version || "—"}</div>
            <div>Model: {health.antigravity_cli.model}</div>
            <div>
              Registered MCPs:{" "}
              {health.antigravity_cli.mcp_servers_registered.length > 0
                ? health.antigravity_cli.mcp_servers_registered.join(", ")
                : "None"}
            </div>
            <div>
              Last Latency:{" "}
              {health.antigravity_cli.last_latency_ms != null
                ? `${Math.round(health.antigravity_cli.last_latency_ms)} ms`
                : "—"}
            </div>
            <div className="truncate text-[10px] text-slate-500" title={health.antigravity_cli.executable}>
              Binary: {health.antigravity_cli.executable || "Not found"}
            </div>
            {health.antigravity_cli.last_error && (
              <div className="rounded border border-amber-200 bg-amber-50 p-1.5 text-[10px] text-amber-900">
                {health.antigravity_cli.last_error}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Antigravity AI Reasoning Worker */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Antigravity CLI Reasoning Invocations (BOT 06)
            </h3>
            <p className="font-mono text-[11px] text-slate-500">
              Model: {health.antigravity_cli.model} • Calls Last Hour:{" "}
              {health.antigravity_cli.calls_last_hour}/{health.antigravity_cli.max_calls_per_hour} •
              Cooldown: {health.antigravity_cli.cooldown_minutes}m
            </p>
          </div>
          <StatusBadge label={health.antigravity_cli.status} />
        </div>

        <div className="max-h-72 overflow-y-auto">
          <table className="w-full border-collapse text-left font-mono text-[11px]">
            <thead className="sticky top-0 bg-slate-50 text-slate-600">
              <tr className="border-b border-slate-200">
                <th className="px-2 py-1">Created UTC</th>
                <th className="px-2 py-1">Symbol</th>
                <th className="px-2 py-1">Status</th>
                <th className="px-2 py-1">Action</th>
                <th className="px-2 py-1">Latency</th>
                <th className="px-2 py-1">Thesis / Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {aiJobs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-2 py-3 text-center text-slate-500">
                    No Antigravity AI reasoning invocations recorded yet (only triggered on qualified candidates).
                  </td>
                </tr>
              ) : (
                aiJobs.map((j, idx) => (
                  <tr key={idx}>
                    <td className="px-2 py-1 text-slate-500">{String(j.created_at)}</td>
                    <td className="px-2 py-1 font-semibold">{String(j.symbol)}</td>
                    <td className="px-2 py-1">
                      <StatusBadge label={String(j.status)} />
                    </td>
                    <td className="px-2 py-1">
                      <StatusBadge label={String(j.action)} />
                    </td>
                    <td className="px-2 py-1">{Math.round(Number(j.latency_ms || 0))}ms</td>
                    <td className="max-w-[360px] truncate px-2 py-1 text-slate-600">
                      {String(j.error_message || j.thesis || "—")}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
