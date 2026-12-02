# Local Integration Record

| Component | Verified Value / Evidence | Status |
|---|---|---|
| OS & Shell | Windows 10/11 x64, PowerShell 5.1 | VERIFIED |
| Python Runtime | Python 3.14.6 (`fastapi`, `uvicorn`, `mcp 1.29.0`, `pydantic`, `pytest`) | VERIFIED |
| Node.js Runtime | Node.js / npm (`next@14.2`, `react@18.3`, `typescript@5.6`) | VERIFIED |
| Antigravity CLI Thinking Engine | `agy.exe` `1.5.22` (`gemini-4-hydrogen-low`, `--output-format json --json-schema`) | OPERATIONAL |
| TradingView MCP | `D:\claude\tradingview-mcp\src\server.js` (78 tools, live `quote_get` & `data_get_ohlcv` H4/H1/M15) | CONNECTED |
| Chrome DevTools MCP | `chrome-devtools-mcp@1.12.0` (32 tools via `--browserUrl http://127.0.0.1:9222`) | CONNECTED |
| Chrome CDP Session | Isolated `%LOCALAPPDATA%\DDA-Agent\ChromeProfile` on `127.0.0.1:9222` | VERIFIED |
| Telegram Credentials | `.env` placeholders empty (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) | UNCONFIGURED |
| Signal-Only Safety | `ExecutionGateway.submit_order()` raises `RuntimeError` | VERIFIED |
