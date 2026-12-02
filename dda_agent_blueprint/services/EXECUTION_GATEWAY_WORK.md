# Execution Gateway WORK.md

## Mission
Convert only valid, risk-approved intents into simulated or broker orders, and reconcile every state change.

## Provider adapter contract
An execution adapter must implement:
- `get_account_state()`
- `get_positions()`
- `get_open_orders()`
- `get_symbol_spec(symbol)`
- `submit_order(intent, idempotency_key)`
- `cancel_order(order_id)`
- `get_order(order_id)`
- `health_check()`

Names above are internal interface examples, not claims about any vendor API.

## Order safeguards
1. Reject unless runtime mode permits the action.
2. Verify symbol allowlist and adapter symbol mapping.
3. Re-check risk decision freshness and approved quantity.
4. Persist intent before network submission.
5. Use idempotency key if supported; otherwise reconcile open orders/positions before retry.
6. Apply bounded request timeout; uncertain result means `SUBMISSION_UNKNOWN`, not automatic resubmission.
7. Track submitted, acknowledged, partial, filled, rejected, cancelled, and expired states.
8. Confirm stop-loss/take-profit protection is accepted by provider; if not, follow a documented emergency policy and alert.
9. Reconcile broker positions against internal ledger on startup and periodically.
10. Store raw provider response with secrets removed.

## Modes
- `observe`: never call order submission.
- `paper`: simulate fills using explicit spread, slippage, fees, and fill model.
- `live`: disabled unless all deployment gates pass.

## Provider caveat
Do not implement a Delta Exchange or MT5 adapter by guessing API endpoints or assuming FX/gold instrument support. Confirm official documentation, account eligibility, instrument specifications, and demo/test environment first. Keep provider-specific logic isolated.

## Acceptance criteria
- Duplicate event cannot create duplicate order.
- Timeout after submission cannot cause blind duplicate submission.
- Every order is traceable to a risk decision and evidence packet.
- Live mode cannot be enabled by AI output.
