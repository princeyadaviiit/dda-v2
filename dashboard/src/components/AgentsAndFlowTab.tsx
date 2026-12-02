"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AgentRun, PipelineState } from "@/lib/types";
import { OrchestrationFlowchart } from "./OrchestrationFlowchart";
import { StatusBadge } from "./StatusBadge";

const AGENTS_META = [
  { id: "BOT_01_SCOUT", name: "BOT 01 — Scout", role: "Deterministic ATR spikes, range expansion, momentum, session" },
  { id: "BOT_02_NEWS", name: "BOT 02 — News", role: "Economic calendar catalyst check & blackout enforcement" },
  { id: "BOT_03_SENTIMENT", name: "BOT 03 — Sentiment", role: "Permitted positioning aggregation / UNKNOWN fallback" },
  { id: "BOT_04_CHARTS", name: "BOT 04 — Charts", role: "H4/H1/M15 ICT structure (OB/FVG/BOS/CHoCH/Liquidity) + MACD/RSI" },
  { id: "BOT_05_RISK", name: "BOT 05 — Risk Gate", role: "Deterministic policy evaluator (min R:R, stops, spreads, kill switch)" },
  { id: "BOT_06_DECISION", name: "BOT 06 — Decision", role: "Antigravity CLI bounded qualitative synthesis over EvidencePacket" },
];

export function AgentsAndFlowTab({ pipeline }: { pipeline: PipelineState }) {
  const [latestByAgent, setLatestByAgent] = useState<Record<string, AgentRun>>({});
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [history, setHistory] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    api
      .getAgents(60)
      .then((res) => {
        setLatestByAgent(res.latest_by_agent || {});
        setRuns(res.runs || []);
      })
      .catch(() => {});
    api
      .getPipeline()
      .then((res) => setHistory(res.history || []))
      .catch(() => {});
  }, [pipeline.last_cycle_completed_utc, pipeline.current_symbol]);

  return (
    <div className="space-y-4">
      <OrchestrationFlowchart pipeline={pipeline} />

      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-3 border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">Six Specialized Agents — Live Execution Status</h2>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {AGENTS_META.map((meta) => {
            const run = latestByAgent[meta.id];
            return (
              <div key={meta.id} className="rounded border border-slate-200 bg-white p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">{meta.name}</span>
                  <StatusBadge label={run?.status || "IDLE"} />
                </div>
                <p className="mt-1 text-[11px] text-slate-500">{meta.role}</p>
                <div className="mt-2 rounded border border-slate-100 bg-slate-50 p-2 font-mono text-[10px] text-slate-700">
                  <div>
                    Symbol: {run?.symbol || "—"} • Latency: {run ? `${run.latency_ms.toFixed(1)}ms` : "—"}
                  </div>
                  <div className="mt-0.5 truncate" title={run?.summary || ""}>
                    Summary: {run?.summary || "No executions yet"}
                  </div>
                  <div className="mt-0.5 text-slate-400">Time: {run?.created_at || "—"}</div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded border border-slate-200 bg-white p-4">
          <h3 className="mb-2 border-b border-slate-100 pb-1.5 text-sm font-semibold text-slate-900">
            Recent Agent Executions
          </h3>
          <div className="max-h-72 overflow-y-auto">
            <table className="w-full border-collapse text-left font-mono text-[11px]">
              <thead className="sticky top-0 bg-slate-50 text-slate-600">
                <tr className="border-b border-slate-200">
                  <th className="px-2 py-1">Agent</th>
                  <th className="px-2 py-1">Symbol</th>
                  <th className="px-2 py-1">Status</th>
                  <th className="px-2 py-1">ms</th>
                  <th className="px-2 py-1">Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.slice(0, 30).map((r) => (
                  <tr key={r.id}>
                    <td className="px-2 py-1 font-medium text-slate-900">{r.agent_name}</td>
                    <td className="px-2 py-1">{r.symbol}</td>
                    <td className="px-2 py-1">
                      <StatusBadge label={r.status} />
                    </td>
                    <td className="px-2 py-1 tabular-nums">{r.latency_ms.toFixed(1)}</td>
                    <td className="max-w-[200px] truncate px-2 py-1 text-slate-600">{r.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-white p-4">
          <h3 className="mb-2 border-b border-slate-100 pb-1.5 text-sm font-semibold text-slate-900">
            Orchestration Cycle History
          </h3>
          <div className="max-h-72 overflow-y-auto">
            <table className="w-full border-collapse text-left font-mono text-[11px]">
              <thead className="sticky top-0 bg-slate-50 text-slate-600">
                <tr className="border-b border-slate-200">
                  <th className="px-2 py-1">Started UTC</th>
                  <th className="px-2 py-1">Trigger</th>
                  <th className="px-2 py-1">Status</th>
                  <th className="px-2 py-1">Scanned</th>
                  <th className="px-2 py-1">Signals / Reject</th>
                  <th className="px-2 py-1">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((h, i) => (
                  <tr key={i}>
                    <td className="px-2 py-1 text-slate-500">{String(h.started_at)}</td>
                    <td className="px-2 py-1">{String(h.trigger_source)}</td>
                    <td className="px-2 py-1">
                      <StatusBadge label={String(h.status)} />
                    </td>
                    <td className="px-2 py-1">{String(h.symbols_scanned)}</td>
                    <td className="px-2 py-1">
                      {String(h.signals_generated)} / {String(h.rejected_count)}
                    </td>
                    <td className="px-2 py-1">{Math.round(Number(h.duration_ms || 0))}ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
