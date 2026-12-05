import type { AgentRun, OverviewResponse, PipelineState, SignalRecord, SystemEvent } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001";

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${path} failed (${res.status}): ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getBaseUrl: () => API_BASE,
  getWsUrl: () => API_BASE.replace(/^http/, "ws") + "/api/ws/live",

  getOverview: () => fetchJson<OverviewResponse>("/api/overview"),
  probeHealth: () => fetchJson("/api/health/probe", { method: "POST" }),
  getAgents: (limit = 80) =>
    fetchJson<{ latest_by_agent: Record<string, AgentRun>; runs: AgentRun[] }>(`/api/agents?limit=${limit}`),
  getSignals: (limit = 100, status = "ALL") =>
    fetchJson<{ count: number; signals: SignalRecord[] }>(`/api/signals?limit=${limit}&status=${status}`),
  getMarketOhlcv: (symbol: string, timeframe = "M15", limit = 60) =>
    fetchJson<{ symbol: string; timeframe: string; count: number; bars: Array<Record<string, unknown>> }>(
      `/api/markets/${symbol}/ohlcv?timeframe=${timeframe}&limit=${limit}`
    ),
  getPipeline: () =>
    fetchJson<{ state: PipelineState; history: Array<Record<string, unknown>> }>("/api/orchestration/pipeline"),
  getMcpStatus: () =>
    fetchJson<{
      tradingview_mcp: Record<string, unknown>;
      chrome_devtools_mcp: Record<string, unknown>;
      chrome_diagnostics: Record<string, unknown>;
      antigravity_cli: Record<string, unknown>;
    }>("/api/mcp/status"),
  getAiWorker: () =>
    fetchJson<{ status: Record<string, unknown>; jobs: Array<Record<string, unknown>> }>("/api/ai-worker"),
  getTelegram: () =>
    fetchJson<{ status: Record<string, unknown>; outbox: Array<Record<string, unknown>> }>("/api/telegram"),
  getLogs: (limit = 150, level = "ALL") =>
    fetchJson<{ count: number; events: SystemEvent[] }>(`/api/logs?limit=${limit}&level=${level}`),
  triggerScan: (blocking = false) =>
    fetchJson<{ status: string }>(`/api/scan?blocking=${blocking}`, { method: "POST" }),
  toggleKillSwitch: (enabled: boolean) =>
    fetchJson<{ kill_switch_active: boolean }>("/api/kill-switch", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  togglePause: (enabled: boolean) =>
    fetchJson<{ paused: boolean }>("/api/pause", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  toggleSystemActive: (enabled: boolean) =>
    fetchJson<{ system_active: boolean }>("/api/system-active", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  updateSelectedSymbols: (symbols: string[]) =>
    fetchJson<{ selected_symbols: string[]; allowed_symbols: string[] }>("/api/symbols/selection", {
      method: "POST",
      body: JSON.stringify({ symbols }),
    }),
};
