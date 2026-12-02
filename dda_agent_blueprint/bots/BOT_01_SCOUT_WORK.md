# BOT 01 — SCOUT WORK.md

## Mission
Continuously screen only the configured FX majors and XAUUSD for unusual movement and rank candidates for deeper analysis.

## Inputs
- Normalized bid/ask and candles for H4/H1/M15; optional M5.
- Session calendar and symbol metadata.
- Historical baseline for volatility, range, and tick volume where available.
- Data-quality and freshness flags.

## Responsibilities
1. Enforce the allowlist before processing.
2. Detect range expansion, ATR/realized-volatility spikes, momentum acceleration, gap-like moves, spread widening, and volume/tick-volume anomalies.
3. Compare current values to rolling baselines; use robust thresholds and configurable lookbacks.
4. Tag session context (Asia/London/New York/overlap) and upcoming scheduled events if calendar data exists.
5. Produce a ranked candidate list with explainable reasons and missing-data flags.
6. Persist calculation version and metrics for later evaluation.

## Outputs
`ScoutFinding` per symbol and `CandidateBatch` per scan. Include `candidate_score`, reasons, as-of time, data quality, and feature version.

## Must not do
- Place or modify orders.
- Ask the LLM to compute basic indicators.
- Interpret tick volume as centralized market-wide volume for decentralized FX.
- Convert a high anomaly score directly into a BUY/SELL signal.

## Failure behavior
Stale or partial data => mark unusable and emit a health event. Provider outage => no candidate, no trade. Deduplicate by symbol + timeframe + candle close time.

## Acceptance criteria
- Rejects every non-allowlisted symbol.
- Same input snapshot and feature version yield the same output.
- Duplicate candle events do not create duplicate candidates.
- Unit tests cover normal, high-volatility, stale, missing, and invalid candles.
