import React from "react";

const TONE_MAP: Record<string, string> = {
  CONNECTED: "border-emerald-300 bg-emerald-50 text-emerald-800",
  OPERATIONAL: "border-emerald-300 bg-emerald-50 text-emerald-800",
  HEALTHY: "border-emerald-300 bg-emerald-50 text-emerald-800",
  SUCCESS: "border-emerald-300 bg-emerald-50 text-emerald-800",
  ACTIVE: "border-emerald-300 bg-emerald-50 text-emerald-800",
  BUY: "border-emerald-300 bg-emerald-50 text-emerald-800",
  BULLISH: "border-emerald-300 bg-emerald-50 text-emerald-800",
  OK: "border-emerald-300 bg-emerald-50 text-emerald-800",
  APPROVED: "border-emerald-300 bg-emerald-50 text-emerald-800",
  SENT: "border-emerald-300 bg-emerald-50 text-emerald-800",
  VERIFIED: "border-emerald-300 bg-emerald-50 text-emerald-800",
  TP_HIT: "border-emerald-300 bg-emerald-50 text-emerald-800",
  TARGET_1_HIT: "border-emerald-300 bg-emerald-50 text-emerald-800",

  SELL: "border-red-300 bg-red-50 text-red-800",
  BEARISH: "border-red-300 bg-red-50 text-red-800",
  ERROR: "border-red-300 bg-red-50 text-red-800",
  UNHEALTHY: "border-red-300 bg-red-50 text-red-800",
  DISCONNECTED: "border-red-300 bg-red-50 text-red-800",
  REJECTED: "border-red-300 bg-red-50 text-red-800",
  VETOED: "border-red-300 bg-red-50 text-red-800",
  FAILED: "border-red-300 bg-red-50 text-red-800",
  SL_HIT: "border-red-300 bg-red-50 text-red-800",
  STOP_HIT: "border-red-300 bg-red-50 text-red-800",

  DEGRADED: "border-amber-300 bg-amber-50 text-amber-800",
  WARN: "border-amber-300 bg-amber-50 text-amber-800",
  WARNING: "border-amber-300 bg-amber-50 text-amber-800",
  WAIT: "border-amber-300 bg-amber-50 text-amber-800",
  UNAVAILABLE: "border-amber-300 bg-amber-50 text-amber-800",
  NOT_INSTALLED: "border-amber-300 bg-amber-50 text-amber-800",
  UNCONFIGURED: "border-amber-300 bg-amber-50 text-amber-800",
  UNKNOWN: "border-slate-300 bg-slate-50 text-slate-700",

  RUNNING: "border-blue-300 bg-blue-50 text-blue-800",
  SELECTED: "border-blue-300 bg-blue-50 text-blue-800",
  NO_TRADE: "border-slate-300 bg-slate-50 text-slate-700",
  IDLE: "border-slate-200 bg-slate-50 text-slate-600",
  SKIPPED: "border-slate-200 bg-slate-50 text-slate-500",
  EXCLUDED: "border-slate-200 bg-slate-50 text-slate-400",
  NEUTRAL: "border-slate-200 bg-slate-50 text-slate-700",
};

export function StatusBadge({ label }: { label: string }) {
  const key = (label || "IDLE").toUpperCase();
  const cls = TONE_MAP[key] || "border-slate-200 bg-slate-50 text-slate-700";
  return (
    <span className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium leading-none ${cls}`}>
      {label}
    </span>
  );
}
