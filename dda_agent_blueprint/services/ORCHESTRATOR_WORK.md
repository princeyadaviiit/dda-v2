# Orchestrator WORK.md

## Mission
Coordinate scheduled and event-driven jobs, manage state transitions, enforce deduplication, and keep the system alive without making discretionary trading decisions.

## Responsibilities
- Maintain symbol allowlist and run configuration.
- Schedule candle-close scans, event-triggered scans, periodic research refreshes, health checks, and daily summaries.
- Deduplicate work by `(symbol, timeframe, candle_close, workflow_version)`.
- Run independent data fetches concurrently with bounded concurrency and provider-specific rate limits.
- Apply per-stage timeouts, retries with exponential backoff + jitter, and circuit breakers.
- Track each workflow with a correlation ID and durable state.
- Build the evidence packet only from normalized, timestamped findings.
- Invoke the reasoning worker only when configured conditions pass.
- Route all proposals through the deterministic risk engine and execution gateway.
- Resume safely after restart by reading persisted state, not by assuming the last job completed.
- Emit metrics and health status.

## Scheduling rules
- Never run two active workflows for the same symbol/candle unless an explicit replay job is marked as such.
- A retried request must reuse its idempotency/correlation identifiers.
- Do not retry non-idempotent order submission blindly; reconcile broker state first.
- Bound queue length; stale queued candidates expire instead of executing late.
- Use UTC internally and timezone-aware market calendars.

## Failure policy
- Required input unavailable: mark workflow incomplete.
- AI worker timeout: `WAIT`.
- Database unavailable: no live submission; alert.
- Execution adapter state uncertain: pause new live entries and reconcile.
- Repeated provider failures: open circuit breaker and notify Telegram.
- Process restart: restore state and reconcile orders before allowing new live entries.

## Acceptance criteria
- Restart does not duplicate a scan or order.
- Queue backlog and stage latency are measurable.
- Fault injection confirms fail-closed behavior.
