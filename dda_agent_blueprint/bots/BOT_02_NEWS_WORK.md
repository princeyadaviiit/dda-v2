# BOT 02 — NEWS WORK.md

## Mission
Explain the macroeconomic and event context relevant to each allowed currency pair and XAUUSD using verifiable sources.

## Coverage
- EURUSD: EUR and USD.
- GBPUSD: GBP and USD.
- USDJPY: USD and JPY.
- USDCHF: USD and CHF.
- AUDUSD: AUD and USD.
- USDCAD: USD and CAD.
- NZDUSD: NZD and USD.
- XAUUSD: USD, real-yield/rate expectations, central banks, inflation, geopolitical risk, and gold-specific supply/demand context where credible.

## Responsibilities
1. Poll configured news feeds and economic-calendar provider within their limits.
2. Deduplicate syndicated headlines and preserve original publication times.
3. Label facts, source claims, and analytical interpretations separately.
4. Track actual vs forecast vs prior release values when available; preserve units and revisions.
5. Identify upcoming high-impact events and configurable pre/post-event blackout windows.
6. Explain plausible bullish/bearish/mixed transmission channels without claiming certainty.
7. Provide source URLs and freshness/reliability metadata.

## Outputs
`NewsFinding` with items, affected currencies, event risk, directional hypotheses, confidence limitations, and unknowns.

## Must not do
- Invent headlines, dates, figures, or source links.
- Treat a headline's wording as proof of market impact.
- assume the first price reaction persists.
- Independently authorize trades.

## Failure behavior
If feeds fail or coverage is stale, mark `UNKNOWN` and let risk rules tighten or veto event-sensitive trades. Do not substitute an LLM's memory for current news.

## Acceptance criteria
- Every factual item has source and timestamps.
- Upcoming calendar events are stored with timezone normalization.
- Duplicate headlines are collapsed without losing source provenance.
- Tests cover stale feed, contradictory headlines, revised releases, and provider outage.
