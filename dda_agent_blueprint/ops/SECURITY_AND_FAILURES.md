# Security, Failure Modes, and Recovery

## Trust boundaries
1. Public feeds and webpages are untrusted data.
2. Antigravity output is an untrusted proposal until schema and policy validation pass.
3. Risk engine is the only source of risk approval.
4. Execution gateway is the only component allowed to access order-submission credentials.
5. Telegram is an authenticated control surface, not an admin shell.

## Fail-closed rules
- Missing/stale price: no new trade.
- Missing news/calendar around required high-impact window: apply configured conservative veto.
- Antigravity timeout, malformed JSON, or unavailable CLI: no new AI-derived trade.
- Risk service/database unavailable: no live order.
- Execution response ambiguous: pause retries and reconcile.
- Broker/ledger mismatch: pause new entries and alert.
- Daily loss or kill switch triggered: block new entries according to policy.
- Unsupported symbol or provider mapping: reject.
- Telegram unavailable: keep system operating safely, queue alerts durably.

## Common failure handling

| Failure | Response |
|---|---|
| Market-data disconnect | mark stale, circuit-break source, notify |
| News API rate limit | backoff; preserve stale label; no fabricated replacement |
| Antigravity process hangs | terminate after timeout; return no decision |
| Duplicate candle/job | idempotent skip |
| Database unavailable | block live execution and alert |
| Server reboot | restore state, reconcile positions/orders, then resume monitoring |
| Broker submit timeout | mark submission unknown; query broker before retry |
| Spread spikes | risk veto |
| Disk nearly full | alert and stop nonessential snapshots; never silently discard order ledger |
| Telegram token leak | rotate token and review logs |

## Audit trail
Record config/ruleset versions, input evidence IDs, decision proposal, risk result, operator commands, order intents, broker responses, and state transitions. Redact credentials and sensitive personal data. Use append-only or access-controlled logs for important execution events.

## Security checklist
- No AI-produced shell commands are executed.
- No secrets appear in prompts, Telegram messages, logs, or git.
- CLI runs with minimum privileges and bounded access.
- Telegram commands are user-ID allowlisted.
- Admin actions require confirmation and are audited.
- Dependencies are pinned and vulnerability updates are reviewed.
- Firewall exposes only required ports; database is not public.
