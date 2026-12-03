# DDA Agent — Complete Capabilities, Features & Dashboard Buttons Guide

This document explains every capability, subsystem, analytical rule, backend API endpoint, launcher script, Telegram command, and interactive dashboard button/control implemented in **DDA Agent**.

---

## 1. Core Purpose & Safety Guarantees

DDA Agent is an autonomous **Forex & Gold (`XAUUSD`) signal-intelligence terminal** built around live TradingView market data, browser diagnostics via Chrome DevTools, deterministic multi-timeframe ICT technical analysis, **Antigravity CLI (`agy.exe`)** qualitative synthesis, and strict deterministic risk gating.

### Hard-Enforced Safety Safeguards
- **SIGNAL-ONLY MODE (No Broker Execution):** [`ExecutionGateway`](backend/services/execution_gateway.py) sets `EXECUTION_ENABLED = False` and `MODE = "SIGNAL_ONLY"`. Calling `submit_order()` or `modify_account()` raises `RuntimeError`.
- **No Trade Fabrication:** When data is stale, incomplete, inside a news blackout, missing direction/invalidation, or below confluence/R:R minimums, the system outputs `NO_TRADE` or `REJECTED` rather than forcing a trade.
- **Zero Secrets Exposed:** Credentials remain in `.env` (gitignored). `Settings.safe_public_config()`, `Settings.redact_secrets()`, `/api/config`, dashboard components, and logs never expose `TELEGRAM_BOT_TOKEN`, chat IDs, or private keys.
- **No Unconfigured Mockups:** If Telegram credentials or sentiment feeds are not configured, subsystems honestly report `UNCONFIGURED` or `UNKNOWN` instead of simulating delivery.

---

## 2. Monitored Markets & Timeframes

Configured in [config/symbols.yaml](config/symbols.yaml):

- **8 Allowlisted Instruments** (anything outside this allowlist is rejected with `UNKNOWN_SYMBOL`):
  - `EURUSD` → `FX:EURUSD` (pip `0.0001`)
  - `GBPUSD` → `FX:GBPUSD` (pip `0.0001`)
  - `USDJPY` → `FX:USDJPY` (pip `0.01`)
  - `USDCHF` → `FX:USDCHF` (pip `0.0001`)
  - `AUDUSD` → `FX:AUDUSD` (pip `0.0001`)
  - `USDCAD` → `FX:USDCAD` (pip `0.0001`)
  - `NZDUSD` → `FX:NZDUSD` (pip `0.0001`)
  - `XAUUSD` → `OANDA:XAUUSD` (pip `0.1`)
- **Multi-Timeframe Hierarchy:**
  - `H4` (`240` min) — Macro directional bias & higher-timeframe structure (default fetch: 60 bars)
  - `H1` (`60` min) — Structural Order Blocks, Fair Value Gaps (FVGs), Premium/Discount & OTE zones (default fetch: 80 bars)
  - `M15` (`15` min) — Execution triggers: BOS, CHoCH, liquidity sweeps, MACD/RSI/EMA momentum (default fetch: 100 bars)
  - `M5` (`5` min) — Optional refinement timeframe

---

## 3. Infrastructure & AI Thinking Engine Capabilities

| Component | Real Implementation | Capability & Role |
|---|---|---|
| **Chrome + Loopback CDP** | Dedicated browser profile `%LOCALAPPDATA%\DDA-Agent\ChromeProfile` listening on `127.0.0.1:9222` | Hosts your authenticated TradingView chart tab and serves live DOM/data inspection over Chrome DevTools Protocol. |
| **TradingView MCP** | `node D:\claude\tradingview-mcp\src\server.js` (78 stdio tools) | Primary live market-data provider: fetches real quotes (`quote_get`), chart state (`chart_get_state`), and OHLCV candles (`H4`, `H1`, `M15`). |
| **Chrome DevTools MCP** | `chrome-devtools-mcp --browserUrl http://127.0.0.1:9222 --no-usage-statistics` (32 stdio tools) | Runs independent browser diagnostics once per cycle (`list_pages`, `list_console_messages`) to report active tabs and console health. |
| **Antigravity CLI Thinking Engine** | `agy.exe` (`model: gemini-4-hydrogen-low` via [config/runtime.yaml](config/runtime.yaml)) | Probed on startup and every 30s (`agy --version` and `agy mcp list`). Runs bounded structured JSON reasoning (`--output-format json` + `--json-schema`) for `BOT 06` Decision synthesis when qualified candidates arise. |
| **Market Data Normalizer** | [backend/adapters/normalizer.py](backend/adapters/normalizer.py) | Enforces instrument allowlist, monotonic UTC timestamps, OHLC integrity, closed-bar checks (`closed_candle_only_for_chart_signals: true`), and freshness max age (`90s`). |
| **SQLite WAL Persistence** | `dda_agent.db` (WAL mode) | Persists market snapshots, OHLCV bars, 6-agent runs, pipeline runs, Antigravity AI reasoning jobs, signals/rejections, Telegram outbox, kill switch flag, and system logs. |

---

## 4. Analytical Engine: The 6 Specialized Agents & Confluence Scoring

Orchestrated continuously every **15 minutes** (`analysis_cycle_minutes: 15`) across all 8 pairs:

### Stage Sequence
`MARKET DATA` → `DATA VALIDATION` → `BOT 01..04` → `CONFLUENCE` → `BOT 06 AI DECISION` → `BOT 05 RISK GATE` → `SIGNAL VALIDATION` → `TELEGRAM` → `DASHBOARD`

### The 6 Agents
1. **BOT 01 — Scout ([backend/agents/scout.py](backend/agents/scout.py)):**
   - Deterministic volatility & momentum screener on closed `M15` bars.
   - Evaluates `ATR(14)`, 20-bar range expansion (`>= 1.30x` or `>= 1.05x`), 5-bar momentum, tick volume ratio, and classifies UTC session (`ASIA`, `LONDON`, `LONDON_NY_OVERLAP`, `NEW_YORK`, `OFF_PEAK`).
2. **BOT 02 — News ([backend/agents/news.py](backend/agents/news.py)):**
   - Checks ForexFactory calendar events for currency impact and enforces event blackout windows (**20 min before** through **15 min after** high-impact events, per [config/risk.yaml](config/risk.yaml)). Returns honest `UNKNOWN` if calendar feed is unreachable.
3. **BOT 03 — Sentiment ([backend/agents/sentiment.py](backend/agents/sentiment.py)):**
   - Aggregates permitted positioning feeds when configured; defaults strictly to `UNKNOWN` rather than fabricating crowd sentiment.
4. **BOT 04 — Charts ([backend/agents/charts.py](backend/agents/charts.py)):**
   - Multi-timeframe deterministic ICT + technical engine:
     - **ICT Structure:** Pivot swing highs/lows (`3`/`3`), **BOS** (Break of Structure), **CHoCH** (Change of Character), **FVG** (Fair Value Gaps >= `0.15x ATR`), unmitigated **Order Blocks**, **Liquidity Pools & Sweeps**, and **OTE Zone** (`0.618–0.786` Fibonacci retracement).
     - **Technical Indicators:** `EMA(20)`, `EMA(50)`, `EMA(200)`, `RSI(14)`, `MACD(12, 26, 9)`, `ATR(14)`.
     - Recognizes setup families (`trend_pullback`, `breakout_retest`, `range_reversal`) with entry zone, invalidation, stop-loss, and multi-target geometry.
5. **BOT 06 — Decision ([backend/agents/decision.py](backend/agents/decision.py) + [backend/services/ai_reasoning_worker.py](backend/services/ai_reasoning_worker.py)):**
   - Builds a sanitized `EvidencePacket` summarizing all findings, disagreements, and missing fields.
   - Invokes **Antigravity CLI** (`agy.exe`) under strict budget guards (`max_ai_calls_per_hour: 16`, `cooldown: 15m` per symbol, `45s` timeout) to produce structured `{action, direction, confidence, thesis, supporting_evidence_ids, contradicting_evidence_ids, invalidations}` JSON.
   - Note: AI **cannot** override deterministic risk rules, invent price levels, or bypass `NO_TRADE`.
6. **BOT 05 — Risk Gate ([backend/agents/risk.py](backend/agents/risk.py)):**
   - Zero-LLM deterministic validator blocking any signal that violates:
     - Allowlist membership or Kill Switch active
     - Freshness (`<= 90s`) & `OK` data quality
     - Symbol-specific max spread pips (`1.8` EURUSD up to `45.0` XAUUSD)
     - News blackout window active
     - Explicit direction & complete Entry/SL/TP geometry on the valid side of entry
     - ATR stop-distance bounds (**`0.5x` to `4.0x` ATR(14)**)
     - Minimum Reward-to-Risk ratio (**`>= 1.5`**, target `2.5`)

### Dual Confluence Scoring ([config/signal.yaml](config/signal.yaml))
- **5-Factor Score (minimum `3 / 5`):**
  1. H4 directional bias aligned (`+1`)
  2. H1 / ICT structure, FVG, or OB support (`+1`)
  3. M15 BOS/CHoCH or liquidity sweep trigger (`+1`)
  4. Momentum / MACD / ATR expansion supportive (`+1`)
  5. Macro news blackout clear & no sentiment conflict (`+1`)
- **100-Point Weighted Model (minimum `60 / 100`):**
  - HTF Structure & FVG: `30` pts
  - LTF Trigger & Liquidity: `25` pts
  - Momentum (MACD/RSI/ATR): `20` pts
  - Order Block & OTE Zone: `15` pts
  - Macro News & Sentiment: `10` pts

---

## 5. Dashboard Capabilities & Complete Button Reference (`http://127.0.0.1:3000`)

The dashboard uses a plain-white minimal financial-terminal design (`dashboard/src`), polling `/api/overview` every `5s` plus live updates over WebSocket `ws://127.0.0.1:8000/api/ws/live`.

### A. Global Header Bar ([TopBar.tsx](dashboard/src/components/TopBar.tsx))
Displays system mode (`SIGNAL-ONLY • NO EXECUTION`), active pair summary, last UTC sync, WebSocket status (`WS LIVE` / `POLLING`), live status badges (`TV MCP`, `DevTools`, `Thinking Engine`, `TG`, `Data: X/8`), and three global control buttons:

| Button | Behavior & Backend Call |
|---|---|
| **`Run Scan`** *(changes to **`Scanning...`** while active)* | Calls `POST /api/scan`. Immediately wakes the orchestrator to execute a full cycle across all 8 instruments. Automatically disabled while a cycle is already running so duplicate loops cannot start. |
| **`Pause`** / **`Resume`** | Calls `POST /api/pause` with `{enabled: !paused}`. Pauses or resumes scheduled 15-minute automatic scans (`Run Scan` can still force a manual scan while paused). |
| **`Kill Switch`** / **`Reset Kill`** | Calls `POST /api/kill-switch` with `{enabled: !kill_switch_active}`. Persists in SQLite; when active, displays a red `KILL SWITCH ACTIVE` banner and causes `BOT 05 Risk Gate` to veto all directional trade entries (`KILL_SWITCH_ACTIVE`). |

### B. Primary Navigation Bar ([page.tsx](dashboard/src/app/page.tsx))
Six top-level navigation tab buttons switch views without reloading the page:

| Tab Button | View Displayed |
|---|---|
| **`Overview`** | System KPIs, interactive orchestration dependency flowchart, 8-instrument quick matrix, recent 6 signal evaluations, and latest 8 system log entries. |
| **`Markets & ICT Analysis`** | Full 8-pair ICT + technical indicator matrix, detailed ICT breakdown for one selected pair, and historical normalized OHLC bars viewer. |
| **`Orchestration & 6 Agents`** | Interactive dependency flowchart, dedicated live execution card for each of the 6 bots, recent agent execution log table, and historical cycle runs table. |
| **`Signals & Risk Policy`** | Deterministic risk rule summary, emergency Kill Switch button, filterable signal & rejection audit table, and full per-signal Audit Record inspector. |
| **`MCP & Antigravity Engine`** | Diagnostic cards for TradingView MCP (discovered tool sample + CDP state), Chrome DevTools MCP (tool count + open browser pages), Antigravity CLI Thinking Engine (`agy` version, model, registered MCPs, latency), and `BOT 06` AI reasoning invocation log. |
| **`Telegram & System Logs`** | Telegram configuration status, sent/queued/failed counters, durable Telegram outbox preview table, and level-filterable System Logs & Errors viewer. |

### C. Controls Inside **`Overview`** ([OverviewTab.tsx](dashboard/src/components/OverviewTab.tsx), [PairSelectorBar.tsx](dashboard/src/components/PairSelectorBar.tsx) & [OrchestrationFlowchart.tsx](dashboard/src/components/OrchestrationFlowchart.tsx))

| Interactive Element | What It Does |
|---|---|
| **`Select All` / `Deselect All` buttons & 8 Pair Toggle Pills** (`EURUSD`..`XAUUSD`) | Persists your chosen analysis pairs via `POST /api/symbols/selection`. Only checked pairs are scanned during analysis cycles (unchecked pairs remain safely excluded while any previously `ACTIVE` signals on them still continue SL/TP hit monitoring). |
| **Table `Analyze` Checkboxes** | Inline checkbox on each row of the Configured Instruments table lets you include/exclude individual pairs directly without leaving the table view. |
| **15 Orchestration Node Buttons** across 6 columns (`TradingView MCP`, `Chrome DevTools MCP`, `Antigravity Thinking Engine`, `Market Data Fetch`, `Data Validation`, `BOT 01 Scout`, `BOT 02 News`, `BOT 03 Sentiment`, `BOT 04 Charts`, `Confluence Scoring`, `BOT 06 AI Decision`, `BOT 05 Risk Gate`, `Signal Validation`, `Telegram Dispatch`, `Dashboard Update`) | Each box in the **Live Orchestration Dependency Flowchart** is an interactive `<button>`. Clicking a node highlights it and toggles the **Node Detail** panel below the chart showing its `id`, `Stage`, `Status`, `Latency (ms)`, `Last Run UTC`, dependency chain (`depends_on`), and execution `Detail` message. Clicking the same node again closes the panel. |
| **Configured Instruments Table Rows** (`EURUSD`..`XAUUSD`) | Clicking anywhere on a symbol row sets it as the active symbol and automatically navigates you to the **`Markets & ICT Analysis`** tab focused on that pair. |

### D. Controls Inside **`Markets & ICT Analysis`** ([MarketsTab.tsx](dashboard/src/components/MarketsTab.tsx) & [PairSelectorBar.tsx](dashboard/src/components/PairSelectorBar.tsx))

| Interactive Element | What It Does |
|---|---|
| **`Select All` / `Deselect All` buttons, Pair Pills & `Analyze` Checkboxes** | Same persistent `POST /api/symbols/selection` control synchronized across the dashboard so you can manage active pairs right inside Markets Analysis too. |
| **Market Matrix Instrument Rows** (`EURUSD`, `GBPUSD`, `USDJPY`, `USDCHF`, `AUDUSD`, `USDCAD`, `NZDUSD`, `XAUUSD`) | Clicking any row highlights it and updates both lower panels: **ICT Structure Breakdown** (`BOS`, `CHoCH`, `Liquidity Sweeps`, `OTE Zone 0.618–0.786`, `FVG`/`OB` counts, `Setup Candidate`) and **Normalized OHLC Bars**. |
| **`H4` button** | Fetches and displays the latest 40 normalized **4-Hour** candles for the selected symbol from `GET /api/markets/{symbol}/ohlcv?timeframe=H4&limit=40` (latest 20 rendered in the scrollable table). |
| **`H1` button** | Fetches and displays normalized **1-Hour** candles (`timeframe=H1`). |
| **`M15` button** *(default)* | Fetches and displays normalized **15-Minute** candles (`timeframe=M15`), showing `Open UTC`, `Open`, `High`, `Low`, `Close`, `Vol`, and `YES` (closed) vs `LIVE` (forming) state. |

### E. Controls Inside **`Orchestration & 6 Agents`** ([AgentsAndFlowTab.tsx](dashboard/src/components/AgentsAndFlowTab.tsx))

| Interactive Element | What It Does |
|---|---|
| **15 Orchestration Node Buttons** | Same interactive flowchart inspector as `Overview`, allowing side-by-side inspection alongside the 6 agent execution cards, `Recent Agent Executions` table, and `Orchestration Cycle History` table. |

### F. Controls Inside **`Signals & Risk Policy`** ([SignalsAndRiskTab.tsx](dashboard/src/components/SignalsAndRiskTab.tsx))

| Button / Clickable Element | What It Does |
|---|---|
| **`ACTIVATE EMERGENCY KILL SWITCH`** / **`KILL SWITCH ON — CLICK TO RESET`** button | Synchronized with the header Kill Switch (`POST /api/kill-switch`). Immediately engages or clears the risk gate emergency stop. |
| **`ALL`** filter button | Shows all recorded signal evaluations (`ACTIVE`, `TP_HIT`, `SL_HIT`, `NO_TRADE`, `REJECTED`). |
| **`ACTIVE`** filter button | Filters the audit table to currently open validated `BUY` / `SELL` signals being monitored for SL/TP hits. |
| **`TP_HIT`** filter button | Filters to previously `ACTIVE` signals whose Take Profit target was reached. |
| **`SL_HIT`** filter button | Filters to previously `ACTIVE` signals whose Stop Loss level was triggered. |
| **`NO_TRADE`** filter button | Filters to valid market scans where no qualified setup met entry thresholds. |
| **`REJECTED`** filter button | Filters to candidate setups blocked by Risk Gate, Confluence minimums, Stale Data, or Kill Switch. |
| **Clickable Signal Audit Table Rows** | Clicking any row opens the **Audit Record** panel beneath the table displaying `Setup`, `Source`, `Data Timestamp UTC`, `Invalidation`, `Rejections`, SL/TP hit `Outcome` details (if closed), full `5-Factor Notes` list, and complete `Reasoning`. |
| **`Close`** button *(inside Audit Record panel)* | Dismisses the expanded Audit Record panel. |

### G. Controls Inside **`MCP & Antigravity Engine`** ([InfraAndDiagnosticsTab.tsx](dashboard/src/components/InfraAndDiagnosticsTab.tsx))

- Displays read-only real-time telemetry for **TradingView MCP** (78 tools, sample tool names, CDP `127.0.0.1:9222` status), **Chrome DevTools MCP** (32 tools, active browser tabs list), **Antigravity CLI Thinking Engine** (`agy.exe` path, version, configured model, registered MCP servers, last probe latency), and the **`BOT 06` AI Reasoning Invocations** table (hourly call count vs quota, per-symbol cooldown, job status, latency, and thesis/error).

### H. Controls Inside **`Telegram & System Logs`** ([TelegramAndLogsTab.tsx](dashboard/src/components/TelegramAndLogsTab.tsx))

| Button | What It Does |
|---|---|
| **`ALL`** log filter button | Shows all persisted system log levels (`INFO`, `WARNING`, `ERROR`). |
| **`INFO`** log filter button | Filters the log stream to informational cycle/health events. |
| **`WARNING`** log filter button | Filters to warnings (e.g., degraded subsystems, unauthorized Telegram user attempts, kill switch activations). |
| **`ERROR`** log filter button | Filters to errors & cycle failures so operators can isolate root causes quickly. |

---

## 6. FastAPI REST & WebSocket API Endpoints (`127.0.0.1:8000`)

Interactive OpenAPI documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Defined in [backend/api/routes.py](backend/api/routes.py):

| Method & Path | Purpose |
|---|---|
| `GET /api/health` | Full `SystemHealth` snapshot (CDP, TradingView MCP, Chrome DevTools MCP, Antigravity CLI, Telegram, SQLite WAL, Data Freshness). |
| `POST /api/health/probe` | Forces an immediate live probe across TradingView MCP, Chrome DevTools MCP, and Antigravity CLI. |
| `GET /api/overview` | Combined payload powering the dashboard (`selected_symbols`, `health`, `pipeline`, `markets`, `signals`, `events`, `config`). |
| `GET /api/markets` | Allowlisted symbols, `selected_symbols`, TradingView mapping, and latest market snapshots. |
| `POST /api/symbols/selection` | Body `{"symbols": [...]}` — persists selected pairs for analysis (`[]` deselects all; only allowlisted symbols accepted). |
| `GET /api/markets/{symbol}/ohlcv` | Normalized OHLCV candles (`timeframe` in `H4`/`H1`/`M15`/`M5`, `limit` `5..300`). |
| `GET /api/signals` | Signal & rejection audit history filterable by `status`, `symbol`, and `limit`. |
| `GET /api/agents` | Latest run per agent (`BOT_01_SCOUT`..`BOT_06_DECISION`) plus recent agent execution history. |
| `GET /api/orchestration/pipeline` | Live flowchart node states plus recent persisted `pipeline_runs`. |
| `GET /api/mcp/status` | Detailed status of TradingView MCP, Chrome DevTools MCP, Chrome page/console diagnostics, and Antigravity CLI. |
| `GET /api/ai-worker` | Antigravity CLI Thinking Engine status & `BOT 06` reasoning jobs history. |
| `GET /api/telegram` | Telegram configuration status, outbox counters, and durable outbox message log. |
| `GET /api/logs` | System logs filterable by `level` and `module`. |
| `GET /api/config` | Safe public configuration (symbols, timeframes, public runtime & risk thresholds; zero secrets). |
| `POST /api/scan` | Triggers an asynchronous scan (`blocking=false`) or waits for full completion (`blocking=true`). |
| `POST /api/pause` | Body `{"enabled": true|false}` — pauses/resumes scheduled 15-minute scans. |
| `POST /api/kill-switch` | Body `{"enabled": true|false}` — activates/deactivates the Risk Gate emergency kill switch. |
| `WS /api/ws/live` | Real-time push stream emitting pipeline and health updates to the dashboard. |

---

## 7. Telegram Bot Capabilities & Commands

When `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `TELEGRAM_ALLOWED_USER_IDS` are set in `.env`:
- **Clean Signal & Outcome Dispatch:**
  - **New `ACTIVE` Signal:** Sends a clean, easy-to-read alert showing direction (`🟢 BUY` / `🔴 SELL`), `Entry` & zone, `Stop Loss`, bulleted `Take Profit` (`TP1`, `TP2`, `TP3`), `Risk/Reward`, `Score`, human-readable `Setup`, and short 1-line `Why` thesis.
  - **Active Signal SL / TP Hit Monitor:** Continuously monitors open `ACTIVE` signals against live market prices (on every scan cycle and every ~30s between cycles when `ACTIVE` signals exist). As soon as an active signal hits Take Profit (`🎯 TP HIT`) or Stop Loss (`🛑 SL HIT`), it transitions the signal status to `TP_HIT` or `SL_HIT` in SQLite and sends a single idempotent Telegram notification with hit level, entry, market price, and UTC timestamp.
  - **Blocked Candidates (`REJECTED`):** Sends a brief summary showing the block reason and score (routine `NO_TRADE` results stay in DB without spamming Telegram). Uses durable SQLite outbox tracking with 3-attempt exponential retry (`2s`, `4s`, `8s`).
- **Authorized Operator Commands** (only numeric user IDs listed in `TELEGRAM_ALLOWED_USER_IDS` are accepted; unauthorized senders are logged as `WARNING` and ignored):
  - `/status` — Reports overall health, execution mode, MCP/Thinking Engine state, and tracked pairs.
  - `/scan` — Triggers an immediate analysis cycle across all 8 instruments.
  - `/pause` — Toggles paused state for scheduled cycles.
  - `/kill` — Toggles the emergency Kill Switch.
  - `/help` — Lists available bot commands.

---

## 8. Windows Launchers, Supervision & Operations Scripts

| Script / Command | Purpose |
|---|---|
| [windows/Start-DDA-FullSystem.ps1](windows/Start-DDA-FullSystem.ps1) | **One-click full system launch:** starts Chrome CDP (`127.0.0.1:9222`) + TradingView, verifies `agy.exe` and MCP registrations (`tradingview`, `chrome-devtools`), starts FastAPI backend (`8000`), builds (if needed) and starts Next.js dashboard (`3000`), and opens the dashboard. Supports `-CdpPort`, `-BackendPort`, `-FrontendPort`, `-NoBrowser`. |
| [windows/Start-DDA-TradingView.ps1](windows/Start-DDA-TradingView.ps1) | Starts only the dedicated Chrome profile (`%LOCALAPPDATA%\DDA-Agent\ChromeProfile`) with loopback CDP (`127.0.0.1:9222`) and `https://www.tradingview.com/chart/`, reusing an already-running instance if healthy. |
| [windows/Stop-DDA-FullSystem.ps1](windows/Stop-DDA-FullSystem.ps1) | Cleanly stops backend (`8000`) and dashboard (`3000`); add `-IncludeChromeCdp` to stop Chrome CDP (`9222`) as well. |
| [ops/supervisor.py](ops/supervisor.py) | Single-instance backend watchdog (`scratch/supervisor.pid` lock, 30s health probe, exponential backoff `5s..120s`, never restarts healthy services). |
| [ops/backup.py](ops/backup.py) | Checkpoints `dda_agent.db` SQLite WAL and creates a timestamped backup under `backups/`. |
| `python -m pytest tests/ -v` | Executes the automated test suite covering ExecutionGateway hard-deny, symbol allowlist, normalizer integrity, ICT indicators, confluence scoring, risk gate, health probes, and orchestrator E2E. |
| `npm --prefix dashboard run build` | Verifies Next.js TypeScript compilation and builds the production dashboard bundle. |
