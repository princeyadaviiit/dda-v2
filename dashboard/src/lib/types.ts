export interface MCPServerStatus {
  name: string;
  configured: boolean;
  connected: boolean;
  status: "CONNECTED" | "DEGRADED" | "DISCONNECTED" | "UNCONFIGURED";
  tool_count: number;
  tools: string[];
  last_checked_utc: string;
  last_error: string | null;
  command: string;
}

export interface ThinkingEngineStatus {
  enabled: boolean;
  cli_available: boolean;
  operational: boolean;
  status: "OPERATIONAL" | "DEGRADED" | "UNAVAILABLE";
  executable: string;
  cli_version: string;
  model: string;
  mcp_servers_registered: string[];
  calls_last_hour: number;
  max_calls_per_hour: number;
  cooldown_minutes: number;
  last_latency_ms: number | null;
  last_checked_utc: string;
  last_error: string | null;
}

export interface PipelineNodeState {
  id: string;
  label: string;
  stage: string;
  status: "IDLE" | "RUNNING" | "SUCCESS" | "WARN" | "ERROR" | "UNAVAILABLE" | "SKIPPED";
  depends_on: string[];
  latency_ms: number;
  last_run_utc: string | null;
  detail: string;
}

export interface PipelineState {
  cycle_id: string | null;
  current_symbol: string | null;
  current_stage: string;
  running: boolean;
  paused: boolean;
  kill_switch_active: boolean;
  last_cycle_started_utc: string | null;
  last_cycle_completed_utc: string | null;
  next_cycle_utc: string | null;
  cycle_interval_seconds: number;
  nodes: PipelineNodeState[];
}

export interface SystemHealth {
  overall_status: "HEALTHY" | "DEGRADED" | "UNHEALTHY";
  execution_mode: string;
  broker_execution_enabled: boolean;
  checked_at_utc: string;
  cdp_connected: boolean;
  cdp_url: string;
  tradingview_mcp: MCPServerStatus;
  chrome_devtools_mcp: MCPServerStatus;
  antigravity_cli: ThinkingEngineStatus;
  telegram: {
    enabled: boolean;
    configured: boolean;
    status: string;
    allowed_user_count: number;
    last_sent_utc: string | null;
    last_error: string | null;
    sent_count: number;
    queued_or_unconfigured_count: number;
    failed_count: number;
  };
  database: {
    path: string;
    mode: string;
    status: string;
  };
  data_freshness: {
    tracked_symbols: number;
    selected_symbols?: number;
    expected_symbols: number;
    last_update_utc: string | null;
    max_data_age_seconds: number | null;
    threshold_seconds: number;
  };
}

export interface MarketSnapshot {
  symbol: string;
  chart_symbol: string;
  exchange: string;
  last_price: number;
  bid: number | null;
  ask: number | null;
  spread_pips: number | null;
  atr_14: number;
  rsi_14: number;
  macd_line: number;
  macd_signal: number;
  macd_hist: number;
  h4_trend: string;
  h1_trend: string;
  m15_trend: string;
  data_quality: string;
  data_age_seconds: number;
  provider_timestamp: string;
  updated_at: string;
  analysis: {
    htf_bias?: string;
    bos?: string[];
    choch?: string[];
    sweeps?: string[];
    fvg_count?: number;
    ob_count?: number;
    ote_zone?: Record<string, number> | null;
    setup_candidate?: boolean;
    setup_type?: string;
    direction?: string | null;
    risk_reward?: number | null;
    scout_score?: number;
    session?: string;
    macd_state?: string;
  };
}

export interface SignalRecord {
  signal_id: string;
  correlation_id: string;
  symbol: string;
  action: "BUY" | "SELL" | "WAIT" | "SKIP";
  direction: "BUY" | "SELL" | null;
  setup_type: string;
  timeframe: string;
  entry_zone: { low: number; high: number } | null;
  entry_price: number | null;
  stop_loss: number | null;
  take_profit: number[];
  invalidation_reason: string;
  planned_rr: number | null;
  five_factor_score: number;
  five_factor_max: number;
  factor_notes: string[];
  confluence_score: number;
  weighted_breakdown: Record<string, number>;
  reasoning: string;
  chart_source: string;
  chart_data_timestamp_utc: string;
  data_age_seconds: number;
  status: string;
  execution_mode: string;
  rejection_reasons: string[];
  agent_summary: Record<string, unknown>;
  created_at: string;
  hit_price?: number | null;
  hit_level?: string | null;
  closed_at?: string | null;
  outcome_reason?: string | null;
}

export interface SystemEvent {
  id: number;
  level: string;
  module: string;
  correlation_id: string;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AgentRun {
  id: number;
  correlation_id: string;
  symbol: string;
  agent_name: string;
  status: string;
  latency_ms: number;
  summary: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface OverviewResponse {
  timestamp_utc: string;
  execution_mode: string;
  broker_execution_enabled: boolean;
  kill_switch_active: boolean;
  paused: boolean;
  system_active: boolean;
  selected_symbols?: string[];
  health: SystemHealth;
  pipeline: PipelineState;
  markets: MarketSnapshot[];
  signals: SignalRecord[];
  events: SystemEvent[];
  config: {
    execution_mode: string;
    live_trading_enabled: boolean;
    allowed_symbols: string[];
    selected_symbols?: string[];
    timeframes: Record<string, string>;
    provider_symbol_map: Record<string, string>;
    risk_policy: Record<string, unknown>;
    signal_scoring: Record<string, unknown>;
    runtime: Record<string, unknown>;
  };
}
