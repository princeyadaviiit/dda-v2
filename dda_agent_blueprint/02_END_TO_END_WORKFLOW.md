# 02 — End-to-End Workflow

## One full analysis cycle

1. **Scheduler wakes** on a closed M15 candle, a meaningful price/volatility event, a scheduled news window, or a manual `/scan` command. Routine health checks run independently.
2. **Fetch and normalize data** for the eight allowlisted symbols. Attach provider timestamp, receive timestamp, timeframe, bid/ask, spread, candle status, and source.
3. **Validate freshness and quality.** Reject stale, malformed, duplicated, out-of-order, or suspicious data. If a required feed is unavailable, mark the symbol `DATA_INCOMPLETE`; do not infer missing values.
4. **Scout** computes movement, volatility, volume/tick-volume anomalies, session context, and candidate ranking.
5. **News** retrieves verified current headlines, calendar events, central-bank context, and country-specific drivers for the currencies in the pair (or USD/gold macro drivers for XAUUSD). Record publication time and source.
6. **Sentiment** aggregates only permitted, timestamped sources. Separate measured sentiment from hype and low-quality chatter. If source coverage is poor, return `UNKNOWN`, not a fabricated score.
7. **Charts** computes H4/H1/M15 context, trend/structure, support/resistance, liquidity areas where the data supports them, and a possible setup with invalidation level.
8. **Orchestrator builds an evidence packet** with source timestamps, disagreements, missing fields, and candidate reasons. It does not ask the LLM to recalculate indicators that scripts already computed.
9. **Antigravity reasoning** is invoked only if a candidate passes the deterministic pre-filter or a scheduled research report is due. It receives bounded input and must return the agreed JSON schema. Timeout or malformed output means `WAIT` / `NO_DECISION`.
10. **Decision bot** checks that the recommendation is grounded in evidence, the setup is not stale, and required fields exist.
11. **Risk engine independently validates** allowed symbol, market status, spread, event blackout, stop distance, risk budget, daily drawdown, concurrent positions, correlated exposure, and risk/reward. It can reject or reduce size.
12. **Execution gateway** records an intent first. In `observe` mode it only reports. In `paper` mode it simulates a fill using explicit spread/slippage assumptions. In `live` mode it submits only a risk-approved intent through the configured provider adapter, with an idempotency key and reconciliation.
13. **Persist everything**: input snapshot or hashes, bot outputs, model prompt/version, response, risk decision, order lifecycle, fill/fees, and timestamps.
14. **Telegram reports** the outcome with a short summary, evidence links, confidence/uncertainty, entry/stop/target only when valid, and reason for WAIT/SKIP/veto.
15. **Watchdog checks liveness** and alerts if workers stall, data is stale, queues grow, the provider disconnects, or disk/database health degrades.

## Event-driven cadence

- Price/candle ingestion: provider-supported cadence; do not poll faster than provider limits.
- Scout and chart calculations: on new candle plus optional threshold-crossing events.
- News/calendar refresh: periodically and around scheduled events.
- Sentiment refresh: less frequent than price ingestion; source limits apply.
- AI reasoning: candidate-driven, rate-limited, with a maximum number of invocations per symbol/time window.
- Risk checks: every proposed trade and again immediately before submission.
- Account reconciliation: periodic and after every order state change.
- Health heartbeat: every 30–60 seconds, independent of analysis.
- A 15-minute full reasoning cycle is a sensible starting cap, not a requirement to wait if an important event occurs. Prevent duplicate AI calls for the same symbol/candle.

## State machine

`NEW_DATA → VALIDATED → SCOUTED → ENRICHED → CHARTED → CANDIDATE → REASONED → RISK_CHECKED → OBSERVE/PAPER/ORDER_INTENT → SUBMITTED → ACKNOWLEDGED → FILLED/PARTIAL/REJECTED/CANCELLED → RECONCILED`

Any failed precondition transitions to `WAITING_DATA`, `SKIPPED`, `VETOED`, or `ERROR_REVIEW`. No error path may default to trade approval.

## Telegram message types

- `SCAN_SUMMARY`: number of symbols scanned, candidates, missing feeds.
- `SETUP_CANDIDATE`: proposed direction, timeframe, setup logic, invalidation, evidence age.
- `TRADE_VETO`: reason code and violated risk rule.
- `PAPER_TRADE`: simulated entry/exit and assumptions.
- `ORDER_STATUS`: broker acknowledgement/fill/rejection (live mode only).
- `HEALTH_ALERT`: process/provider/database issue.
- `DAILY_REPORT`: trades, realized/unrealized P&L as provided by account adapter, drawdown, rule violations, and data-quality statistics.

Telegram is an output and limited control plane, not the canonical state store.
