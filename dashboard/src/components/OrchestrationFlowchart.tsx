"use client";

import React, { useState } from "react";
import type { PipelineNodeState, PipelineState } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

const STAGE_COLUMNS: Array<{ title: string; ids: string[] }> = [
  { title: "1. Infrastructure", ids: ["tradingview_mcp", "chrome_devtools_mcp", "antigravity_engine"] },
  { title: "2. Ingestion", ids: ["market_data", "data_validation"] },
  { title: "3. Analytical Agents", ids: ["bot_01_scout", "bot_02_news", "bot_03_sentiment", "bot_04_charts"] },
  { title: "4. Confluence & AI", ids: ["confluence", "bot_06_decision"] },
  { title: "5. Risk & Validation", ids: ["bot_05_risk", "signal_validation"] },
  { title: "6. Dispatch & Output", ids: ["telegram", "dashboard"] },
];

function borderForStatus(status: string): string {
  switch (status) {
    case "SUCCESS":
      return "border-emerald-300 bg-white";
    case "RUNNING":
      return "border-blue-400 bg-blue-50/40";
    case "WARN":
    case "UNAVAILABLE":
      return "border-amber-300 bg-white";
    case "ERROR":
      return "border-red-300 bg-red-50/30";
    default:
      return "border-slate-200 bg-white";
  }
}

export function OrchestrationFlowchart({ pipeline }: { pipeline: PipelineState | null | undefined }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const nodes = pipeline?.nodes || [];
  const nodeMap = new Map<string, PipelineNodeState>(nodes.map((n) => [n.id, n]));
  const selected = selectedId ? nodeMap.get(selectedId) : null;

  return (
    <section className="rounded border border-slate-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Live Orchestration Dependency Flowchart
          </h2>
          <p className="font-mono text-[11px] text-slate-500">
            Cycle: {pipeline?.cycle_id ? pipeline.cycle_id.slice(0, 8) : "NONE"} • Stage:{" "}
            {pipeline?.current_stage || "IDLE"}
            {pipeline?.current_symbol ? ` (${pipeline.current_symbol})` : ""} • Next Scheduled:{" "}
            {pipeline?.next_cycle_utc || "Pending"}
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          <StatusBadge label={pipeline?.running ? "RUNNING" : "IDLE"} />
          <span className="font-mono text-slate-500">
            Interval: {Math.round((pipeline?.cycle_interval_seconds || 900) / 60)}m
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {STAGE_COLUMNS.map((col) => (
          <div key={col.title} className="rounded border border-slate-100 bg-slate-50/60 p-2">
            <div className="mb-2 border-b border-slate-200 pb-1 font-mono text-[11px] font-semibold uppercase tracking-wide text-slate-600">
              {col.title}
            </div>
            <div className="space-y-2">
              {col.ids.map((id) => {
                const node = nodeMap.get(id);
                if (!node) return null;
                const isSelected = selectedId === node.id;
                return (
                  <button
                    key={node.id}
                    type="button"
                    onClick={() => setSelectedId(isSelected ? null : node.id)}
                    className={`w-full rounded border p-2 text-left transition-colors hover:border-slate-400 ${borderForStatus(
                      node.status
                    )} ${isSelected ? "ring-1 ring-slate-900" : ""}`}
                  >
                    <div className="flex items-start justify-between gap-1.5">
                      <span className="text-xs font-medium text-slate-900">{node.label}</span>
                      <StatusBadge label={node.status} />
                    </div>
                    <p className="mt-1 line-clamp-2 font-mono text-[10px] text-slate-600">
                      {node.detail || "No run data yet"}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-slate-400">
                      <span>{node.latency_ms > 0 ? `${node.latency_ms}ms` : "—"}</span>
                      <span>
                        {node.depends_on.length > 0 ? `deps: ${node.depends_on.length}` : "root"}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {selected && (
        <div className="mt-3 rounded border border-slate-200 bg-slate-50 p-3 font-mono text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-slate-900">
              Node Detail: {selected.label} ({selected.id})
            </span>
            <StatusBadge label={selected.status} />
          </div>
          <div className="mt-1.5 grid grid-cols-1 gap-1 text-[11px] text-slate-700 md:grid-cols-3">
            <div>Stage: {selected.stage}</div>
            <div>Latency: {selected.latency_ms} ms</div>
            <div>Last Run UTC: {selected.last_run_utc || "—"}</div>
          </div>
          <div className="mt-1 text-[11px] text-slate-600">
            Dependencies: {selected.depends_on.length ? selected.depends_on.join(" → ") : "None (Root Process)"}
          </div>
          <div className="mt-1 text-[11px] text-slate-800">Detail: {selected.detail || "—"}</div>
        </div>
      )}
    </section>
  );
}
