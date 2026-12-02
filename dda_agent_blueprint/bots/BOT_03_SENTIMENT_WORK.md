# BOT 03 — SENTIMENT WORK.md

## Mission
Estimate market narrative and positioning tone while separating genuine signal from hype, spam, and small-sample noise.

## Inputs
Approved public/social/news-derived sentiment sources, timestamped messages, engagement metadata where permitted, symbol/currency mapping, and source reliability configuration.

## Responsibilities
1. Ingest only sources whose API terms and rate limits permit this use.
2. Remove spam, duplicates, bots where detectable, promotional posts, and irrelevant ticker mentions.
3. Map discussion to a specific currency or gold; ambiguous references are discarded.
4. Classify bullish, bearish, neutral/mixed, and hype/uncertainty separately.
5. Aggregate with source diversity and freshness weighting, not raw likes alone.
6. Expose sample count, coverage, bias risks, and source concentration.
7. Return `UNKNOWN` when coverage or sample size is inadequate.

## Outputs
`SentimentFinding` with nullable score, label, hype score, sample count, source list, and limitations.

## Must not do
- Scrape restricted sources or bypass access controls.
- Treat social sentiment as a reliable predictor by itself.
- Allow sentiment to override price structure, event risk, or risk rules.
- Present a numeric score as calibrated probability without validation.

## Failure behavior
Rate limit or source outage => retain last snapshot only with a clear stale marker; do not silently treat old sentiment as current.

## Acceptance criteria
- Sentiment is reproducible from stored sample IDs and model/config version.
- Low sample size and source concentration lower reliability.
- Tests cover sarcasm/ambiguity, spam, conflicting sources, and stale data.
