# BOT 05 — RISK WORK.md

## Mission
Independently protect the account and enforce deterministic risk policy before any simulated or real order.

## Core principle
This bot is a policy evaluator, not an LLM. Risk rules run in ordinary code and cannot be overridden by the Decision bot or Antigravity.

## Checks
1. Symbol is explicitly allowlisted.
2. Market/account/provider status is healthy and order capability is verified.
3. Quote, spread, setup, and news/calendar data are fresh enough.
4. Trade is not inside configured event blackout or market closure.
5. Stop loss is present, valid, on the correct side, and beyond minimum broker constraints.
6. Position size is calculated from account equity, risk budget, stop distance, contract/tick value, conversion rates, and broker lot rules.
7. Max risk per trade, daily loss, weekly drawdown, max open trades, max total exposure, and correlated exposure are respected.
8. Existing positions/orders are reconciled before approving another intent.
9. Risk/reward and minimum reward threshold meet configuration.
10. Kill switch, manual pause, or circuit breaker is not active.
11. Intent has not expired and has not already been processed.
12. A final risk check is repeated immediately before submission.

## Conservative starting policy (configuration, not a promise)
- Default mode: `observe`; next `paper`.
- Live mode disabled by default.
- Example research-only cap: 0.25% account equity risk per trade, maximum 1% daily loss, maximum 3 concurrent positions, and a hard daily kill switch. These are example settings to be reviewed, not personalized financial advice or guaranteed safe values.
- Do not add to a losing position automatically. No martingale or unbounded grid.
- When account equity or tick value cannot be verified, reject sizing.

## Outputs
`RiskDecision` with approval, reason codes, approved size, estimated loss, post-trade exposure, rule version, and timestamp.

## Must not do
- Accept AI-provided position size without recalculation.
- Relax rules to make a candidate pass.
- Use a fallback size when conversion rates or contract metadata are missing.
- Automatically resume live trading after a critical fault without an explicit policy.

## Acceptance criteria
- Property tests show no approved size exceeds configured risk under valid metadata.
- Any missing critical input rejects the trade.
- Duplicate intent cannot pass twice.
- Kill switch blocks all new entries and can cancel pending entries according to configured policy.
