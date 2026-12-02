# DDA Agent — Autonomous Forex & Gold Signal Intelligence System

> **SIGNAL-ONLY MODE ENFORCED** — Broker execution is permanently disabled (`ExecutionGateway.submit_order()` raises `RuntimeError`).

## Architecture

```
TradingView (Chrome CDP 127.0.0.1:9222)
   ├── TradingView MCP (78 tools, D:\claude\tradingview-mcp) ──▶ MarketDataNormalizer
   └── Chrome DevTools MCP (32 tools) ─────────────────────────▶ Browser Diagnostics
                                                                      │
Market Data (H4/H1/M15) → Data Validation → Six Agents (Scout, News, Sentiment, Charts, Risk, Decision/Antigravity)
   → ICT Confluence & Signal Engine → Risk Gate → Telegram Outbox → Next.js Plain-White Dashboard
```

## Monitored Instruments & Timeframes

- **Allowlisted Symbols (8):** `EURUSD`, `GBPUSD`, `USDJPY`, `USDCHF`, `AUDUSD`, `USDCAD`, `NZDUSD`, `XAUUSD`
- **Timeframes:** `H4` (context), `H1` (structure/OB/FVG/OTE), `M15` (liquidity sweeps/BOS/CHoCH/MACD/RSI triggers), `M5` (optional refinement)

## Quick Start (Windows)

1. Launch dedicated Chrome with TradingView on loopback CDP (`127.0.0.1:9222`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-TradingView.ps1
   ```
2. Start Backend API & Continuous 15-Minute Orchestrator (`127.0.0.1:8000`):
   ```powershell
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
3. Start Plain-White Financial Terminal Dashboard (`127.0.0.1:3000`):
   ```powershell
   npm --prefix dashboard run start -- -H 127.0.0.1 -p 3000
   ```
4. Or launch all components cleanly (skipping already-listening ports):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-FullSystem.ps1
   ```

## Tests

```powershell
python -m pytest tests/ -v
npm --prefix dashboard run build
```

## Missing / Unconfigured External Dependencies (Honest Status)

- **`.dat` configuration file:** Not present on host; documented and reported in `/api/health` (`nt2.dat_file_present = false`).
- **NT-2 thinking-engine process:** No NT-2 binary, service, or endpoint installed on host; `NT2Client` honestly reports `NOT_INSTALLED` without simulation.
- **Telegram credentials:** Set `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `TELEGRAM_ALLOWED_USER_IDS` in `.env` (gitignored) to enable live Telegram delivery and `/status`, `/scan`, `/pause`, `/kill` commands.
