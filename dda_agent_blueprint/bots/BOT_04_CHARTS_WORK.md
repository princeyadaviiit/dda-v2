# BOT 04 — CHARTS WORK.md

## Mission
Turn normalized price data into a clear, multi-timeframe market-structure and trade-setup description.

## Timeframe responsibilities
- H4: macro structure, directional context, major swing levels.
- H1: current structure, range/trend, important support/resistance.
- M15: setup confirmation, trigger conditions, invalidation.
- M5: optional refinement; must not create a setup that contradicts required higher-timeframe rules.

## Responsibilities
1. Compute indicators in code with versioned formulas (ATR, range, swing points, trend measures, candle features).
2. Identify trend/range state and relevant levels using documented deterministic rules.
3. If implementing ICT-inspired concepts, define each rule precisely (e.g. swing liquidity, displacement, fair-value gap, break of structure) and test it; avoid vague labels.
4. Generate conditional setup geometry: entry zone, stop, target(s), invalidation, and expiry.
5. Calculate risk/reward from executable-side prices and expected spread/slippage assumptions.
6. Flag conflicts between timeframes and data gaps.
7. Supply chart snapshot references or serialized candles for audit.

## Outputs
`ChartFinding` with levels, structure, setup candidate, conditions, stop/target geometry, and limitations.

## Must not do
- Claim a visual pattern exists without enough data.
- Repaint a closed-candle signal after the fact.
- Place orders or change risk limits.
- Infer centralized volume from OTC FX tick volume.

## Failure behavior
Insufficient candle history or inconsistent data => `NO_SETUP` / `DATA_INCOMPLETE`. If setup is no longer valid by decision time, expire it.

## Acceptance criteria
- Indicators match reference calculations within tolerance.
- Backtests use only information available at each historical timestamp.
- No look-ahead bias or repainting in closed-candle strategies.
- Tests cover trend, range, false breakout, gaps, and stale setup expiry.
