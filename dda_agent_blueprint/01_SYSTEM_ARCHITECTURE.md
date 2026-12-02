# 01 — System Architecture

## Architecture overview

```mermaid
flowchart TD
    MD[Broker / Market Data Adapter] --> ING[Data Ingestion + Normalization]
    NEWS[News / Economic Calendar Providers] --> NEWSBOT[Bot 02: News]
    SOCIAL[Approved Sentiment Sources] --> SENTBOT[Bot 03: Sentiment]
    ING --> SCOUT[Bot 01: Scout]
    ING --> CHARTS[Bot 04: Charts]
    SCOUT --> BUS[Event Bus / Job Queue]
    NEWSBOT --> BUS
    SENTBOT --> BUS
    CHARTS --> BUS
    BUS --> ORCH[Orchestrator]
    ORCH --> PACK[Evidence Packet Builder]
    PACK --> AI[Antigravity Reasoning Worker]
    AI --> DEC[Bot 06: Decision]
    DEC --> RISK[Bot 05 + Deterministic Risk Engine]
    RISK -->|veto / observe / paper / approved live intent| GATE[Execution Gateway]
    GATE --> BROKER[Validated Broker Adapter]
    GATE --> DB[(PostgreSQL / SQLite for local single-node)]
    ORCH --> DB
    SCOUT --> DB
    NEWSBOT --> DB
    SENTBOT --> DB
    CHARTS --> DB
    RISK --> DB
    GATE --> DB
    DB --> TG[Telegram Reporter]
    ORCH --> HEALTH[Health / Metrics / Watchdog]
    HEALTH --> TG
```

## Components and ownership

| Component | Owns | Must not own |
|---|---|---|
| Ingestion | polling, timestamps, symbol normalization, data quality | trading decisions |
| Scout | unusual movement/volume/volatility alerts | order placement |
| News | event facts, source quality, currency impact hypotheses | inventing headlines |
| Sentiment | source-backed aggregate tone and hype detection | treating social posts as facts |
| Charts | multi-timeframe structure, levels, setup geometry | bypassing risk |
| Decision | combine structured findings into BUY/SELL/WAIT/SKIP proposal | execution credentials |
| Risk engine | hard limits, size, exposure, correlation, event/spread vetoes | LLM interpretation |
| Execution gateway | idempotent order lifecycle and broker adapter | strategy generation |
| Orchestrator | schedule, deduplicate, coordinate, recover | silently bypassing failed agents |
| Telegram | concise notifications and commands with authorization | becoming the source of truth |
| Persistence | audit trail and reproducibility | storing secrets in plaintext |

## Deployment topology

A single dedicated Linux VPS is sufficient for the first version if the workload is modest. Run each service as a separate process/container under a supervisor. Keep a single active scheduler initially to avoid duplicate jobs. Use PostgreSQL if multiple workers or durable concurrent writes are needed; SQLite is acceptable for a single-process prototype with careful locking and backups.

Suggested processes:
- `dda-orchestrator`
- `dda-market-data`
- `dda-research-workers` (news/sentiment fetches)
- `dda-reasoning-worker` (invokes Antigravity CLI only when requested)
- `dda-execution-gateway`
- `dda-telegram`
- `dda-watchdog`

## Timeframe policy

- H4: broad directional context and major levels.
- H1: market structure and setup context.
- M15: confirmation and setup eligibility.
- M5: optional entry refinement only; never required for every scan.
- A closed-candle strategy should not use an unfinished candle as if it were final. Tick/price alerts may run more frequently, but reasoning should be event-driven and bounded.

## Execution design

Use provider interfaces such as `MarketDataProvider`, `NewsProvider`, `SentimentProvider`, and `ExecutionProvider`. Strategy code uses normalized internal models, not vendor-specific payloads. The FX/gold execution provider must be verified against the actual account. Delta Exchange is not assumed to support these instruments simply because it supports derivatives elsewhere.

## Why not six autonomous LLMs?

Six separate LLM loops add latency, cost, conflicting interpretations, and failure modes. The six “bots” should be modular analysis workers, mostly deterministic. Antigravity is one reasoning service invoked after the evidence packet is complete. This is cheaper, easier to test, and easier to audit.
