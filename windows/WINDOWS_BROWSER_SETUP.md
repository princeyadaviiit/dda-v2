# Windows Chrome + TradingView DevTools Setup

## Purpose
`Start-DDA-TradingView.ps1` launches Google Chrome with an isolated user profile (`%LOCALAPPDATA%\DDA-Agent\ChromeProfile`) and Chrome DevTools Protocol bound strictly to `127.0.0.1:9222`, opening `https://www.tradingview.com/chart/`.

## Security Rules
- DevTools binds strictly to `127.0.0.1` (loopback only). Never bind `0.0.0.0` or forward port `9222`.
- Do not store TradingView credentials in `.env`, YAML, or scripts. Sign into TradingView manually in the isolated Chrome profile.
- Both `tradingview-mcp` (`D:\claude\tradingview-mcp\src\server.js`) and `chrome-devtools-mcp` (`--browserUrl http://127.0.0.1:9222`) attach to this local loopback browser session.

## Run
```powershell
powershell -ExecutionPolicy Bypass -File .\windows\Start-DDA-TradingView.ps1
```
