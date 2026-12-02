"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { SystemEvent, SystemHealth } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

export function TelegramAndLogsTab({
  health,
  events,
}: {
  health: SystemHealth;
  events: SystemEvent[];
}) {
  const [outbox, setOutbox] = useState<Array<Record<string, unknown>>>([]);
  const [levelFilter, setLevelFilter] = useState<string>("ALL");

  useEffect(() => {
    api
      .getTelegram()
      .then((res) => setOutbox(res.outbox || []))
      .catch(() => {});
  }, [health.checked_at_utc]);

  const filteredLogs = events.filter((e) =>
    levelFilter === "ALL" ? true : e.level === levelFilter
  );

  return (
    <div className="space-y-4">
      {/* Telegram Status & Outbox */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Telegram Notification Service</h2>
            <p className="font-mono text-[11px] text-slate-500">
              Configured: {String(health.telegram.configured)} • Sent: {health.telegram.sent_count} •
              Queued/Unconfigured: {health.telegram.queued_or_unconfigured_count} • Failed:{" "}
              {health.telegram.failed_count}
            </p>
          </div>
          <StatusBadge label={health.telegram.status} />
        </div>

        {health.telegram.last_error && (
          <div className="mb-3 rounded border border-amber-200 bg-amber-50 p-2 font-mono text-[11px] text-amber-900">
            {health.telegram.last_error}
          </div>
        )}

        <div className="max-h-60 overflow-y-auto">
          <table className="w-full border-collapse text-left font-mono text-[11px]">
            <thead className="sticky top-0 bg-slate-50 text-slate-600">
              <tr className="border-b border-slate-200">
                <th className="px-2 py-1">Created UTC</th>
                <th className="px-2 py-1">Type</th>
                <th className="px-2 py-1">Symbol</th>
                <th className="px-2 py-1">Status</th>
                <th className="px-2 py-1">Preview</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {outbox.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-2 py-3 text-center text-slate-500">
                    No Telegram dispatches queued yet.
                  </td>
                </tr>
              ) : (
                outbox.map((m, idx) => (
                  <tr key={idx}>
                    <td className="px-2 py-1 text-slate-500">{String(m.created_at)}</td>
                    <td className="px-2 py-1">{String(m.event_type)}</td>
                    <td className="px-2 py-1 font-semibold">{String(m.symbol)}</td>
                    <td className="px-2 py-1">
                      <StatusBadge label={String(m.status)} />
                    </td>
                    <td className="max-w-[360px] truncate px-2 py-1 text-slate-600">
                      {String(m.body_markdown)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* System Logs */}
      <div className="rounded border border-slate-200 bg-white p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
          <h3 className="text-sm font-semibold text-slate-900">System Logs & Errors</h3>
          <div className="flex gap-1">
            {(["ALL", "INFO", "WARNING", "ERROR"] as const).map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setLevelFilter(lvl)}
                className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                  levelFilter === lvl
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>
        <div className="max-h-80 overflow-y-auto font-mono text-[11px]">
          {filteredLogs.map((ev) => (
            <div
              key={ev.id}
              className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-100 py-1.5"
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
