# Testing and Rollout Plan

## Phase 0 — Repository audit
Inventory current modules, dependencies, broker/data providers, scheduler, database, Telegram code, and environment variables. Map each file to this design. Preserve working code; do not replace integrations before validating their real capabilities.

## Phase 1 — Deterministic foundation
- Add typed models and symbol allowlist.
- Add normalized data adapters and freshness checks.
- Add structured logs, correlation IDs, persistence, and health checks.
- Unit-test indicators and risk calculations.
- Keep mode `observe`.

## Phase 2 — Research agents
Implement Scout, News, Sentiment, and Charts as pure workers over normalized inputs. Store evidence and source metadata. Run historical replay and compare outputs.

## Phase 3 — Antigravity adapter
Confirm installed CLI supports the required noninteractive invocation. Build a subprocess adapter with timeout, schema validation, prompt versioning, and redaction. Test malformed output, prompt injection, timeout, and CLI unavailability.

## Phase 4 — Decision and risk
Implement Decision schema validation and deterministic risk gate. Test all rejection paths. Risk tests must pass before any execution adapter is considered.

## Phase 5 — Paper execution
Use a broker-independent paper engine. Include spread, slippage, commission, rejected fills, partial fills if relevant, and stop/target behavior. Paper performance is not proof of future profitability.

## Phase 6 — Demo account / read-only reconciliation
Verify account data and contract specs against the actual provider. Test market hours, symbol aliases, volume increments, stop protection, order status reconciliation, and disconnect recovery.

## Phase 7 — Limited live pilot (optional)
Only after explicit user authorization and passing tests:
- set a small, pre-agreed risk budget;
- enable live mode via audited local configuration;
- monitor every order and protection status;
- retain emergency kill switch;
- never increase limits automatically based on a profitable streak.

## Required test suites
- Unit: indicators, symbol mapping, risk sizing, event windows, state machine.
- Contract: each provider adapter against its documented schema/demo environment.
- Integration: end-to-end workflow with fixture data.
- Replay/backtest: point-in-time data, realistic costs, no look-ahead bias.
- Fault injection: stale feed, API outage, rate limit, database loss, CLI timeout, Telegram outage, ambiguous order submission, server restart.
- Security: prompt injection, unauthorized Telegram user, secret leakage, symbol spoofing, replayed command.
- Load: bounded concurrency, queue growth, memory use, provider rate limits.

## Go-live gates
- No critical test failures.
- No duplicate-order path in tests.
- Risk calculations independently reviewed.
- Provider and symbols verified for actual account.
- Backup restore tested.
- Alerts and kill switch tested.
- Live mode remains off until these gates are explicitly accepted.
