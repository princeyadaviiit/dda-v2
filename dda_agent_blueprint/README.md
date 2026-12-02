# DDA Agent — 24/7 Forex & Gold Intelligence Blueprint

**Status:** Architecture/specification pack, not a deployed or tested trading system.  
**Scope:** EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, USD/CAD, NZD/USD, and XAU/USD (gold).  
**Decision model:** Antigravity CLI is invoked only for bounded reasoning. Scripts own polling, calculations, validation, risk enforcement, persistence, notifications, and any permitted order submission.

## Read this pack in order

1. `01_SYSTEM_ARCHITECTURE.md`
2. `02_END_TO_END_WORKFLOW.md`
3. `03_DATA_CONTRACTS.md`
4. `bots/BOT_01_SCOUT_WORK.md` through `bots/BOT_06_DECISION_WORK.md`
5. `services/AI_REASONING_WORKER.md`
6. `services/ORCHESTRATOR_WORK.md`
7. `services/RISK_ENGINE_WORK.md`
8. `services/EXECUTION_GATEWAY_WORK.md`
9. `services/TELEGRAM_WORK.md`
10. `ops/DEPLOYMENT_24_7.md`
11. `ops/SECURITY_AND_FAILURES.md`
12. `ops/TESTING_AND_ROLLOUT.md`

## Core design rules

- **One orchestrator, six specialized agents, one independent risk engine.**
- Agents produce typed findings; they do not directly place orders.
- Antigravity receives a compact, sanitized evidence packet and returns a schema-validated recommendation. It never gets broker credentials or unrestricted shell access.
- Deterministic code handles market data polling, indicators, candle calculations, risk checks, idempotency, order lifecycle, storage, and Telegram delivery.
- Risk engine can veto every proposed trade. The AI cannot override a veto.
- Start in **observe-only**, then **paper trading**. Live execution remains disabled until explicit configuration and tests are complete.
- Only the allowlisted symbols are eligible. Unknown symbols are rejected at ingestion and execution.
- No system can guarantee profitable trades or accurate probabilities. Scores are calibrated research estimates, not certainty.

## Important provider compatibility gate

Do not assume TradingView MCP, Binance, or Delta Exchange provides executable FX-major and XAU/USD instruments for the user's account. Before coding an adapter, verify the exact provider, account, symbols, market-data entitlement, order types, minimum size, fees, and trading hours. The architecture supports separate market-data and execution adapters; a broker/MT5 adapter may be needed for FX and gold. Provider-specific code must not leak into strategy logic.

## Initial universe

- `EURUSD`, `GBPUSD`, `USDJPY`, `USDCHF`, `AUDUSD`, `USDCAD`, `NZDUSD`, `XAUUSD`
- Normalize broker aliases (for example `XAUUSD.a`) through explicit configuration, never fuzzy symbol matching.
- No crypto, indices, equities, exotic FX, or other instruments.

## Runtime modes

- `observe`: data and reports only; no simulated or live orders.
- `paper`: simulated fills with spread/slippage assumptions; no broker orders.
- `live`: real orders, disabled by default and gated by explicit opt-in, broker adapter validation, risk limits, and deployment checklist.

## Repository shape (recommended)

```text
dda-agent/
  README.md
  01_SYSTEM_ARCHITECTURE.md
  02_END_TO_END_WORKFLOW.md
  03_DATA_CONTRACTS.md
  bots/
    BOT_01_SCOUT_WORK.md
    BOT_02_NEWS_WORK.md
    BOT_03_SENTIMENT_WORK.md
    BOT_04_CHARTS_WORK.md
    BOT_05_RISK_WORK.md
    BOT_06_DECISION_WORK.md
  services/
    ORCHESTRATOR_WORK.md
    AI_REASONING_WORKER.md
    RISK_ENGINE_WORK.md
    EXECUTION_GATEWAY_WORK.md
    TELEGRAM_WORK.md
  ops/
    DEPLOYMENT_24_7.md
    SECURITY_AND_FAILURES.md
    TESTING_AND_ROLLOUT.md
  config/
    symbols.example.yaml
    risk.example.yaml
    runtime.example.yaml
  .env.example
```

## First implementation milestone

Audit the existing repository before replacing anything. Map current modules to these responsibilities, preserve working integrations where valid, add adapters behind interfaces, and migrate one layer at a time. Do not rewrite the whole codebase blind.
