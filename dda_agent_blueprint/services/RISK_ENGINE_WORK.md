# Deterministic Risk Engine WORK.md

## Role
The risk engine is the final policy gate before an order intent can be submitted. It should be a library/service with deterministic unit tests and no dependency on an LLM.

## Required calculations
- Risk amount = account equity × configured risk fraction.
- Position size = risk amount divided by monetary loss per unit between entry and stop, adjusted for contract specifications, tick/pip value, currency conversion, and broker volume increments.
- Recalculate with current quote and broker metadata immediately before submission.
- Include commissions, spread, and a configurable slippage allowance where data supports it.
- Calculate aggregate exposure and pair correlations from current positions and pending orders.

## Hard rejection cases
Unknown symbol, missing stop, invalid side/price, stale quote, unknown tick value/contract size, excessive spread, closed market, event blackout, breached drawdown, exceeded exposure, duplicate intent, expired setup, disabled live mode, kill switch, or unavailable account reconciliation.

## Result
Return an immutable risk decision with `approved`, `reason_codes`, `approved_size`, `estimated_loss`, `exposure_after`, and `ruleset_version`. Execution gateway must verify the decision ID and timestamp.

## No hidden overrides
Any override must be an explicit, authenticated, audited configuration change—not a chat message interpreted by the model. Emergency kill switch must be available locally and via an authenticated Telegram command.
