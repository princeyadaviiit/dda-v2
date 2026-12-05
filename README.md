# DDA Agent — Autonomous Forex & Gold Signal Intelligence System

> **SIGNAL-ONLY MODE ENFORCED** — Broker order execution is permanently disabled at the code level (`ExecutionGateway.submit_order()` raises `RuntimeError`).
>
> For a complete explanation of every project capability, analytical rule, API route, Telegram command, and **every single dashboard button**, see [FEATURES_AND_CAPABILITIES.md](FEATURES_AND_CAPABILITIES.md).

---

## 1. Architecture Overview

```text
Google Chrome (Loopback CDP 127.0.0.1:9222, TradingView Chart Tab)
  ├── TradingView MCP (78 tools, D:\claude\tradingview-mcp\src\server.js)
  │     └── H4 / H1 / M15 OHLCV + Live Quotes + Study Values
  └── Chrome DevTools MCP (32 tools, chrome-devtools-mcp --browserUrl http://127.0.0.1:9222)
        └── Browser Page, DOM & Console Diagnostics

Pipeline:
  MARKET DATA (TradingView MCP)
    → DATA VALIDATION (MarketDataNormalizer: allowlist, monotonic UTC, closed-candle check)
    → SIX AGENTS:
        • BOT 01 Scout     (deterministic ATR spikes, range expansion, momentum, session)
        • BOT 02 News      (ForexFactory economic calendar & blackout window)
        • BOT 03 Sentiment (approved source / honest UNKNOWN fallback)
        • BOT 04 Charts    (4H context, 1H structure, 15M ICT OB/FVG/BOS/CHoCH/Liquidity + MACD/RSI/EMA)
        • BOT 06 Decision  (Antigravity CLI Thinking Engine: agy.exe bounded JSON synthesis)
        • BOT 05 Risk      (deterministic policy gate: min 1.5 R:R, ATR stop bounds, spread, kill switch)
    → CONFLUENCE & SIGNAL VALIDATION (5-factor >= 3/5 and 100-pt confluence >= 60/100)
    → TELEGRAM OUTBOX & COMMANDS
    → NEXT.JS PLAIN-WHITE FINANCIAL TERMINAL DASHBOARD (127.0.0.1:3000)
```

### Monitored Universe & Timeframes
- **9 Allowlisted Instruments:** `EURUSD`, `GBPUSD`, `USDJPY`, `USDCHF`, `AUDUSD`, `USDCAD`, `NZDUSD`, `XAUUSD`, `BTCUSD`
- **Timeframes:** `H4` (macro directional context), `H1` (structure / Order Blocks / FVGs / OTE), `M15` (liquidity sweeps / BOS / CHoCH / MACD & RSI triggers), `M5` (optional refinement)

---

## 2. How to Launch Everything (Recommended One-Click Launcher)

From `D:\projects\DDA-agent` in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-FullSystem.ps1
```

This single script automatically:
1. Launches Chrome with an isolated profile (`%LOCALAPPDATA%\DDA-Agent\ChromeProfile`), loopback **Chrome DevTools Protocol** on `127.0.0.1:9222`, and opens **TradingView** (`https://www.tradingview.com/chart/`).
2. Verifies **Antigravity CLI Thinking Engine** (`agy.exe`) and ensures both `tradingview` and `chrome-devtools` MCP servers are registered (`agy mcp list`).
3. Starts the **FastAPI Backend & Continuous 15-Minute Orchestrator** at `http://127.0.0.1:8001` (without spawning duplicates if already listening).
4. Builds (if needed) and starts the **Next.js Plain-White Terminal Dashboard** at `http://127.0.0.1:3000`, then opens it in your browser.

To stop the backend and dashboard cleanly (and optionally the Chrome CDP window):
```powershell
powershell -ExecutionPolicy Bypass -File .\windows\Stop-DDA-FullSystem.ps1
# Or include Chrome CDP:
powershell -ExecutionPolicy Bypass -File .\windows\Stop-DDA-FullSystem.ps1 -IncludeChromeCdp
```

---

## 3. Manual Step-by-Step Launch (Chrome DevTools, TradingView, Backend, Dashboard)

If you want to launch and inspect each component individually:

### Step 1: Launch Chrome with TradingView + Chrome DevTools CDP (`127.0.0.1:9222`)
```powershell
powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-TradingView.ps1
```
- On first run, log into your TradingView account in the Chrome window that opens; the session stays saved in `%LOCALAPPDATA%\DDA-Agent\ChromeProfile`.
- Verify Chrome DevTools CDP is active:
  ```powershell
  Invoke-WebRequest -Uri "http://127.0.0.1:9222/json/list" -UseBasicParsing | Select-Object -ExpandProperty Content
  ```

### Step 2: Verify TradingView MCP, Chrome DevTools MCP & Antigravity CLI Thinking Engine
Confirm all MCP servers and the Antigravity CLI thinking engine are configured and ready:
```powershell
agy --version
agy mcp list
```
Expected `agy mcp list` entries:
- `tradingview` → `node D:\claude\tradingview-mcp\src\server.js`
- `chrome-devtools` → `node ...\chrome-devtools-mcp.js --browserUrl http://127.0.0.1:9222 --no-usage-statistics`

You can also start **Chrome DevTools MCP** or **TradingView MCP** standalone over stdio for manual debugging:
```powershell
# Standalone Chrome DevTools MCP attached to TradingView Chrome CDP 9222:
npx -y chrome-devtools-mcp --browserUrl http://127.0.0.1:9222 --no-usage-statistics

# Standalone TradingView MCP:
node D:\claude\tradingview-mcp\src\server.js
```

### Step 3: Start the FastAPI Backend & Continuous 15-Minute Orchestrator (`127.0.0.1:8001`)
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```
- Health endpoint: `http://127.0.0.1:8001/api/health`
- Full API docs: `http://127.0.0.1:8001/docs`
- Live WebSocket stream: `ws://127.0.0.1:8001/api/ws/live`

### Step 4: Start the Next.js Financial Terminal Dashboard (`127.0.0.1:3000`)
```powershell
npm --prefix dashboard run build
npm --prefix dashboard run start -- -H 127.0.0.1 -p 3000
```
Open [http://127.0.0.1:3000](http://127.0.0.1:3000) in your browser.

*(Optional)* For 24/7 supervised auto-restart of the backend:
```powershell
python ops/supervisor.py
```

---

## 4. Configuring Telegram Alerts (Optional)

1. Edit `.env` (never commit secrets) and fill in:
   ```env
   TELEGRAM_BOT_TOKEN=your_bot_token
   TELEGRAM_CHAT_ID=your_chat_id
   TELEGRAM_ALLOWED_USER_IDS=your_numeric_telegram_user_id
   ```
2. Restart the backend. Authorized Telegram commands supported: `/status`, `/scan`, `/pause`, `/kill`, `/help`.
3. When left blank, the dashboard and `/api/health` display Telegram status as `UNCONFIGURED` while logging outbox previews to SQLite.

---

## 5. Verification, Tests & Backups

```powershell
# Backend unit, security, indicator & orchestration tests
python -m pytest tests/ -v

# Dashboard TypeScript & production bundle check
npm --prefix dashboard run build

# SQLite WAL checkpoint & backup snapshot
python ops/backup.py
```
