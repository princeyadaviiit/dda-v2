# 24/7 Deployment Plan

## Recommended first deployment
- Dedicated Linux VPS in a stable region with reliable outbound connectivity.
- 2 vCPU / 4 GB RAM is a reasonable starting point for a light Python service; size from measured memory/CPU and provider requirements rather than treating this as a guarantee.
- Persistent disk for database, logs, and audit records.
- systemd or Docker Compose with restart policies and health checks.
- PostgreSQL for durable multi-worker use; SQLite only for a deliberately single-process prototype.
- NTP/time synchronization, UTC internal timestamps, log rotation, automated encrypted backups, and a disk-usage alert.

## Process supervision
Every long-running process must have:
- restart-on-failure with bounded restart storm handling;
- `/health` or equivalent local health check;
- structured logs with correlation IDs;
- graceful shutdown and state persistence;
- resource and queue limits;
- non-root OS account and least-privilege file permissions.

## Secrets
Keep API keys in a protected environment file or secret manager outside the repository. Set restrictive permissions. Never commit `.env`, tokens, private keys, account passwords, or real account identifiers. Rotate credentials if exposed.

## Startup sequence
1. Load and validate configuration.
2. Verify clock and database.
3. Validate allowlist and provider symbol mapping.
4. Connect to market-data provider and validate freshness.
5. Connect to execution provider in read-only/reconciliation mode.
6. Reconcile internal order ledger with broker state.
7. Start scheduled workers.
8. Keep live order submission disabled until all explicit gates pass.

## Observability
Track:
- service uptime and last successful heartbeat;
- provider connectivity and data age;
- candles processed and duplicate count;
- AI invocations, timeout rate, cost/latency if available;
- queue depth and stage latency;
- risk veto counts by reason;
- order state mismatches;
- Telegram delivery failures;
- database size, disk space, CPU and memory.

## Backup and recovery
- Daily database backup plus retention policy.
- Test restore, not just backup creation.
- Persist order intents and execution events transactionally.
- On restart, reconcile live account state before any new entry.
- If account state cannot be reconciled, fail closed and alert.

## 24/7 does not mean nonstop trading
The service may run 24/7 while the strategy respects forex market hours, holidays, rollover spreads, broker maintenance, and gold trading breaks. Outside approved conditions it should monitor and report, not force trades.
