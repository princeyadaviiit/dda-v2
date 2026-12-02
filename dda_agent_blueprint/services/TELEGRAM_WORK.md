# Telegram Reporter WORK.md

## Mission
Deliver concise, actionable status and decision reports and accept only a small, authenticated set of control commands.

## Outbound messages
- Candidate: symbol, direction proposal, timeframe, setup/invalidations, evidence freshness, confidence caveat.
- Risk veto: rejected rule and reason code.
- Paper result: simulated prices, fees/slippage assumptions, R-multiple, and outcome.
- Live order: intent ID, provider order ID, status, size, protection status.
- Daily summary: scans, candidates, decisions, paper/live trades, P&L sourced from ledger/account, drawdown, uptime, data issues.
- Health alert: service/provider failure, stale data, queue lag, database or disk issue.

## Commands
Suggested minimum: `/status`, `/scan`, `/pause`, `/resume_paper`, `/kill`, `/help`.
- `/status` and `/scan` are read-only or request a bounded analysis job.
- `/pause` stops new entries.
- `/resume_paper` resumes paper mode only.
- `/kill` activates the emergency no-new-entry switch and follows configured pending-order policy.
- Do not provide a casual `/enable_live` command. Live activation should require a separate audited local deployment/configuration action.

## Authentication
Allow only configured Telegram numeric user IDs. Validate every callback and command. Unknown users get no sensitive response. Store bot token in a secret environment variable, never source control. Rate-limit commands and log operator actions.

## Reliability
Use durable outbox records for important notifications, retry Telegram delivery with backoff, and deduplicate by message/event ID. Telegram outage must not stop risk checks or persistence.

## Formatting
Avoid implying certainty. Distinguish proposal, paper trade, broker-submitted order, and confirmed fill. Include UTC timestamp and local display time where helpful.
