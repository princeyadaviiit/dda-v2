"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { OverviewResponse } from "@/lib/types";
import { TopBar } from "@/components/TopBar";
import { OverviewTab } from "@/components/OverviewTab";
import { MarketsTab } from "@/components/MarketsTab";
import { AgentsAndFlowTab } from "@/components/AgentsAndFlowTab";
import { SignalsAndRiskTab } from "@/components/SignalsAndRiskTab";
import { InfraAndDiagnosticsTab } from "@/components/InfraAndDiagnosticsTab";
import { TelegramAndLogsTab } from "@/components/TelegramAndLogsTab";

type TabId = "overview" | "markets" | "agents" | "signals" | "infra" | "logs";

const TABS: Array<{ id: TabId; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "markets", label: "Markets & ICT Analysis" },
  { id: "agents", label: "Orchestration & 6 Agents" },
  { id: "signals", label: "Signals & Risk Policy" },
  { id: "infra", label: "MCP & Antigravity Engine" },
  { id: "logs", label: "Telegram & System Logs" },
];

export default function DashboardPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [selectedSymbol, setSelectedSymbol] = useState<string>("EURUSD");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const loadOverview = useCallback(async () => {
    try {
      const res = await api.getOverview();
      setData(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach backend API at 127.0.0.1:8000");
    }
  }, []);

  useEffect(() => {
    loadOverview();
    const timer = setInterval(loadOverview, 5000);
    return () => clearInterval(timer);
  }, [loadOverview]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;
    try {
      ws = new WebSocket(api.getWsUrl());
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = () => {
        if (!closed) loadOverview();
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      closed = true;
      ws?.close();
    };
  }, [loadOverview]);

  const handleScan = async () => {
    setBusyAction("scan");
    try {
      await api.triggerScan(false);
      await loadOverview();
    } finally {
      setBusyAction(null);
    }
  };

  const handleTogglePause = async () => {
    if (!data) return;
    setBusyAction("pause");
    try {
      await api.togglePause(!data.paused);
      await loadOverview();
    } finally {
      setBusyAction(null);
    }
  };

  const handleToggleKillSwitch = async () => {
    if (!data) return;
    setBusyAction("kill");
    try {
      await api.toggleKillSwitch(!data.kill_switch_active);
      await loadOverview();
    } finally {
      setBusyAction(null);
    }
  };

  const handleToggleSystemActive = async () => {
    if (!data) return;
    setBusyAction("system");
    try {
      await api.toggleSystemActive(!data.system_active);
      await loadOverview();
    } finally {
      setBusyAction(null);
    }
  };

  const handleUpdateSelectedSymbols = async (symbols: string[]) => {
    setBusyAction("pairs");
    try {
      await api.updateSelectedSymbols(symbols);
      await loadOverview();
    } finally {
      setBusyAction(null);
    }
  };

  const activeSelection = data ? (data.selected_symbols ?? data.config.allowed_symbols) : [];

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <TopBar
        data={data}
        busyAction={busyAction}
        wsConnected={wsConnected}
        onScan={handleScan}
        onTogglePause={handleTogglePause}
        onToggleKillSwitch={handleToggleKillSwitch}
        onToggleSystemActive={handleToggleSystemActive}
      />

      <nav className="border-b border-slate-200 bg-slate-50/70">
        <div className="mx-auto flex max-w-[1440px] flex-wrap gap-1 px-4 py-2">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`rounded border px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === t.id
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-transparent bg-transparent text-slate-600 hover:border-slate-200 hover:bg-white hover:text-slate-900"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </nav>

      <main className="mx-auto max-w-[1440px] p-4">
        {error && (
          <div className="mb-4 rounded border border-red-300 bg-red-50 p-3 font-mono text-xs text-red-800">
            Backend connection error: {error}
          </div>
        )}

        {!data ? (
          <div className="rounded border border-slate-200 bg-white p-6 font-mono text-xs text-slate-500">
            Connecting to DDA Agent backend at {api.getBaseUrl()}...
          </div>
        ) : (
          <>
            {activeTab === "overview" && (
              <OverviewTab
                data={data}
                selectedSymbols={activeSelection}
                busyPairs={busyAction === "pairs"}
                onUpdateSelectedSymbols={handleUpdateSelectedSymbols}
                onSelectSymbol={(sym) => {
                  setSelectedSymbol(sym);
                  setActiveTab("markets");
                }}
              />
            )}
            {activeTab === "markets" && (
              <MarketsTab
                markets={data.markets}
                allowedSymbols={data.config.allowed_symbols}
                selectedSymbols={activeSelection}
                busyPairs={busyAction === "pairs"}
                onUpdateSelectedSymbols={handleUpdateSelectedSymbols}
                initialSymbol={selectedSymbol}
              />
            )}
            {activeTab === "agents" && <AgentsAndFlowTab pipeline={data.pipeline} />}
            {activeTab === "signals" && (
              <SignalsAndRiskTab
                signals={data.signals}
                riskPolicy={data.config.risk_policy}
                killSwitchActive={data.kill_switch_active}
                onToggleKillSwitch={handleToggleKillSwitch}
              />
            )}
            {activeTab === "infra" && <InfraAndDiagnosticsTab health={data.health} />}
            {activeTab === "logs" && (
              <TelegramAndLogsTab health={data.health} events={data.events} />
            )}
          </>
        )}
      </main>
    </div>
  );
}
