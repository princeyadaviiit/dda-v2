# Windows Chrome + TradingView + Chrome DevTools Setup

## What This Does
`Start-DDA-TradingView.ps1` launches a dedicated Google Chrome instance using profile `%LOCALAPPDATA%\DDA-Agent\ChromeProfile`, with Chrome DevTools Protocol (CDP) bound strictly to loopback `127.0.0.1:9222`, and opens `https://www.tradingview.com/chart/`.

Both MCP servers attach directly to this same local CDP endpoint:
1. **TradingView MCP** (`D:\claude\tradingview-mcp\src\server.js`) reads OHLCV bars, live quotes, symbol state, and indicator values from the TradingView chart tab.
2. **Chrome DevTools MCP** (`chrome-devtools-mcp --browserUrl http://127.0.0.1:9222`) inspects browser tabs, console logs, DOM state, and network requests across both TradingView and the local dashboard.

## Launch Browser Only
```powershell
powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-TradingView.ps1
```

## Verify CDP Is Listening
Open `http://127.0.0.1:9222/json/list` or run:
```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:9222/json/list" -UseBasicParsing | Select-Object -ExpandProperty Content
```

## Security Notes
- DevTools binds strictly to `127.0.0.1` (loopback only). Never bind `0.0.0.0` or forward port `9222`.
- Do not store TradingView credentials in scripts or `.env`. Log in once inside the isolated Chrome window; the session persists in `%LOCALAPPDATA%\DDA-Agent\ChromeProfile`.
