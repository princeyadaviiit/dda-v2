"use client";

import React, { useState } from "react";
import type { SignalRecord } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

export function SignalsAndRiskTab({
  signals,
  riskPolicy,
  killSwitchActive,
  onToggleKillSwitch,
}: {
  signals: SignalRecord[];
  riskPolicy: Record<string, unknown>;
  killSwitchActive: boolean;
  onToggleKillSwitch: () => void;
}) {
  const [filter, setFilter] = useState<"ALL" | "ACTIVE" | "TP_HIT" | "SL_HIT" | "NO_TRADE" | "REJECTED">("ALL");
  const [selected, setSelected] = useState<SignalRecord | null>(null);

  const filtered = signals.filter((s) => (filter === "ALL" ? true : s.status === filter));

  return (
    <div className="space-y-4">
      {/* Deterministic Risk Policy Bar */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Central Signal Validation & Risk Policy (Zero LLM • SIGNAL-ONLY)
            </h2>
            <p className="mt-0.5 font-mono text-[11px] text-slate-600">
              Mode: SIGNAL_ONLY • Live Execution: DISABLED (Hard-Deny) • Min R:R:{" "}
              {String(riskPolicy.minimum_risk_reward ?? 1.5)} • Target R:R:{" "}
              {String(riskPolicy.target_risk_reward ?? 2.5)} • ATR Stop Bounds:{" "}
              {String(riskPolicy.min_stop_atr_multiple ?? 0.5)}x–
              {String(riskPolicy.max_stop_atr_multiple ?? 4.0)}x
            </p>
          </div>
          <button
            type="button"
            onClick={onToggleKillSwitch}
            className={`rounded border px-3 py-1.5 font-mono text-xs font-medium ${
              killSwitchActive
                ? "border-red-600 bg-red-600 text-white"
                : "border-red-300 bg-white text-red-700 hover:bg-red-50"
            }`}
          >
            {killSwitchActive ? "KILL SWITCH ON — CLICK TO RESET" : "ACTIVATE EMERGENCY KILL SWITCH"}
          </button>
        </div>
      </div>

      {/* Signal History & Audit Table */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <h3 className="text-sm font-semibold text-slate-900">
            Signal History, Risk Rejections & NO TRADE Audit
          </h3>
          <div className="flex flex-wrap gap-1">
            {(["ALL", "ACTIVE", "TP_HIT", "SL_HIT", "NO_TRADE", "REJECTED"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`rounded border px-2 py-1 font-mono text-[11px] ${
                  filter === tab
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left font-mono text-[11px]">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <th className="px-2 py-1.5">Time UTC</th>
                <th className="px-2 py-1.5">Symbol</th>
                <th className="px-2 py-1.5">Action</th>
                <th className="px-2 py-1.5">Status</th>
                <th className="px-2 py-1.5">Entry / SL / TP</th>
                <th className="px-2 py-1.5">R:R</th>
                <th className="px-2 py-1.5">Confluence</th>
                <th className="px-2 py-1.5">Reasoning / Rejection</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-2 py-4 text-center text-slate-500">
                    No records match filter {filter}.
                  </td>
                </tr>
              ) : (
                filtered.map((s) => (
                  <tr
                    key={s.signal_id}
                    onClick={() => setSelected(s)}
                    className="cursor-pointer hover:bg-slate-50"
                  >
                    <td className="px-2 py-1.5 text-slate-500">{s.created_at}</td>
                    <td className="px-2 py-1.5 font-semibold text-slate-900">{s.symbol}</td>
                    <td className="px-2 py-1.5">
                      <StatusBadge label={s.action} />
                    </td>
                    <td className="px-2 py-1.5">
                      <StatusBadge label={s.status} />
                    </td>
                    <td className="px-2 py-1.5 tabular-nums text-slate-700">
                      {s.entry_price
                        ? `${s.entry_price} | SL ${s.stop_loss ?? "—"} | TP ${s.take_profit?.[0] ?? "—"}`
                        : "—"}
                    </td>
                    <td className="px-2 py-1.5 tabular-nums">{s.planned_rr ?? "—"}</td>
                    <td className="px-2 py-1.5 tabular-nums">
                      {s.confluence_score}/100 ({s.five_factor_score}/5)
                    </td>
                    <td className="max-w-[320px] truncate px-2 py-1.5 text-slate-600">
                      {s.hit_level
                        ? `[${s.hit_level} @ ${s.hit_price ?? "—"}] ${s.outcome_reason || s.reasoning}`
                        : s.rejection_reasons.length > 0
                        ? `[${s.rejection_reasons.join(", ")}] ${s.reasoning}`
                        : s.reasoning}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <div className="rounded border border-slate-300 bg-slate-50 p-4 font-mono text-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-2">
            <span className="font-semibold text-slate-900">
              Audit Record — {selected.symbol} ({selected.signal_id})
            </span>
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="rounded border border-slate-300 bg-white px-2 py-0.5 text-[11px]"
            >
              Close
            </button>
          </div>
          <div className="mt-2 grid grid-cols-1 gap-2 text-[11px] md:grid-cols-2">
            <div>
              <div>Setup: {selected.setup_type} ({selected.timeframe})</div>
              <div>Source: {selected.chart_source}</div>
              <div>Data Timestamp UTC: {selected.chart_data_timestamp_utc}</div>
              <div>Invalidation: {selected.invalidation_reason}</div>
              <div>Rejections: {selected.rejection_reasons.join(", ") || "None"}</div>
              {selected.hit_level && (
                <div>
                  Outcome: {selected.status} ({selected.hit_level} @ {selected.hit_price ?? "—"}, closed {selected.closed_at || "—"})
                </div>
              )}
            </div>
            <div>
              <div>5-Factor Notes:</div>
              <ul className="list-disc pl-4 text-slate-600">
                {selected.factor_notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          </div>
          <div className="mt-2 rounded border border-slate-200 bg-white p-2 text-[11px] text-slate-800">
            Reasoning: {selected.reasoning}
          </div>
        </div>
      )}
    </div>
  );
}
