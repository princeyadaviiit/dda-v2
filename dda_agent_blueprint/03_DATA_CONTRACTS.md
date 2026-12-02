# 03 — Data Contracts

All timestamps are UTC internally. Render local time only in user-facing reports. Every object should include `schema_version`.

## Common envelope

```json
{
  "schema_version": "1.0",
  "event_id": "uuid",
  "event_type": "market.candle.closed",
  "created_at": "2026-01-01T00:00:00Z",
  "source": "provider-adapter-name",
  "symbol": "EURUSD",
  "correlation_id": "uuid",
  "payload": {}
}
```

## Normalized candle

```json
{
  "symbol": "EURUSD",
  "timeframe": "M15",
  "open_time": "2026-01-01T00:00:00Z",
  "close_time": "2026-01-01T00:15:00Z",
  "open": 1.1000,
  "high": 1.1010,
  "low": 1.0990,
  "close": 1.1005,
  "tick_volume": 1234,
  "is_closed": true,
  "provider_timestamp": "2026-01-01T00:15:01Z",
  "received_at": "2026-01-01T00:15:02Z"
}
```

Prices above are illustrative only, not market data.

## Scout finding

Required fields: `symbol`, `as_of`, `candidate_score`, `movement_metrics`, `data_quality`, `reasons[]`, `missing_fields[]`. Score must be deterministic and versioned. Do not call it a probability unless calibrated against out-of-sample outcomes.

## News finding

Required fields: `symbol_or_currency`, `as_of`, `items[]`, `event_risk`, `directional_hypothesis`, `evidence_quality`, `unknowns[]`. Each item contains `headline`, `source`, `url`, `published_at`, `retrieved_at`, `event_time` when applicable, and `fact_summary`. Store fact and interpretation separately.

## Sentiment finding

Required fields: `symbol`, `as_of`, `score` (nullable), `label` (`BULLISH`, `BEARISH`, `MIXED`, `UNKNOWN`), `sample_count`, `source_coverage`, `hype_score` (nullable), `sources[]`, `limitations[]`. Low sample count or stale inputs must force `UNKNOWN` or low reliability.

## Chart finding

Required fields: `symbol`, `as_of`, `timeframes[]`, `structure`, `levels[]`, `setup_candidate`, `invalidation`, `entry_zone`, `stop`, `targets[]`, `risk_reward`, `conditions[]`, `limitations[]`. Levels include method, timeframe, price, and confidence/reliability.

## Decision proposal

```json
{
  "schema_version": "1.0",
  "symbol": "EURUSD",
  "as_of": "2026-01-01T00:15:00Z",
  "action": "WAIT",
  "direction": null,
  "setup_id": null,
  "entry": null,
  "stop_loss": null,
  "take_profit": [],
  "time_horizon": "intraday",
  "confidence": 0.0,
  "confidence_meaning": "qualitative model confidence, not win probability",
  "thesis": "Insufficient aligned evidence.",
  "supporting_evidence_ids": [],
  "contradicting_evidence_ids": [],
  "invalidations": [],
  "missing_information": [],
  "model_id": "configured-antigravity-model",
  "prompt_version": "decision-v1",
  "created_at": "2026-01-01T00:15:03Z"
}
```

Allowed actions: `BUY`, `SELL`, `WAIT`, `SKIP`. `BUY` and `SELL` are proposals, not authorization to execute.

## Risk decision

Must include `approved: boolean`, `mode`, `reason_codes[]`, `approved_size`, `max_loss_estimate`, `exposure_after`, `checked_at`, `ruleset_version`. No downstream component can override `approved=false`.

## Order intent

Must include unique `intent_id`, `idempotency_key`, `symbol`, `side`, `quantity`, `order_type`, `entry constraints`, `stop_loss`, `take_profit`, `risk_decision_id`, `created_at`, and expiry. Never submit an intent without a valid risk decision and unexpired setup.

## Data quality states

`OK`, `STALE`, `MISSING`, `OUT_OF_ORDER`, `DUPLICATE`, `INVALID_PRICE`, `SPREAD_TOO_WIDE`, `PROVIDER_DISCONNECTED`, `UNKNOWN_SYMBOL`. Unknown or failed states are not tradable.
