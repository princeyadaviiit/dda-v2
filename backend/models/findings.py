"""Structured output contracts for Scout, News, Sentiment, and Charts agents."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from .contracts import DataQuality, Direction, SetupType, utc_iso


class ScoutFinding(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    candidate_score: float = 0.0
    is_candidate: bool = False
    movement_metrics: dict[str, float] = Field(default_factory=dict)
    atr_14: float = 0.0
    range_expansion: float = 1.0
    momentum_5bar: float = 0.0
    session: str = "OFF_PEAK"
    data_quality: DataQuality = DataQuality.OK
    reasons: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    feature_version: str = "scout-v1.0"


class NewsItem(BaseModel):
    headline: str
    source: str
    url: str = ""
    published_at: str
    retrieved_at: str = Field(default_factory=utc_iso)
    event_time: str | None = None
    currency: str = ""
    impact: Literal["HIGH", "MEDIUM", "LOW", "UNKNOWN"] = "UNKNOWN"
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None
    fact_summary: str = ""


class NewsFinding(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    items: list[NewsItem] = Field(default_factory=list)
    event_risk: Literal["HIGH", "MEDIUM", "LOW", "UNKNOWN"] = "UNKNOWN"
    blackout_active: bool = False
    minutes_to_event: int | None = None
    directional_hypothesis: str = "NEUTRAL"
    evidence_quality: Literal["VERIFIED", "STALE", "UNKNOWN"] = "UNKNOWN"
    unknowns: list[str] = Field(default_factory=list)


class SentimentFinding(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    score: float | None = None
    label: Literal["BULLISH", "BEARISH", "MIXED", "UNKNOWN"] = "UNKNOWN"
    sample_count: int = 0
    source_coverage: Literal["ADEQUATE", "LOW", "NONE"] = "NONE"
    hype_score: float | None = None
    sources: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ICTZone(BaseModel):
    kind: str
    timeframe: str
    low: float
    high: float
    midpoint: float | None = None
    mitigated: bool = False
    timestamp: str = ""


class ChartFinding(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    timeframes: list[str] = Field(default_factory=lambda: ["H4", "H1", "M15"])
    structure: str = "RANGE"
    htf_bias: Literal["BULLISH", "BEARISH", "NEUTRAL"] = "NEUTRAL"
    h4_structure: str = "NEUTRAL"
    h1_structure: str = "NEUTRAL"
    m15_structure: str = "NEUTRAL"
    bos_events: list[str] = Field(default_factory=list)
    choch_events: list[str] = Field(default_factory=list)
    fvgs: list[ICTZone] = Field(default_factory=list)
    order_blocks: list[ICTZone] = Field(default_factory=list)
    liquidity_sweeps: list[str] = Field(default_factory=list)
    levels: list[dict[str, Any]] = Field(default_factory=list)
    ote_zone: dict[str, float] | None = None
    indicators: dict[str, Any] = Field(default_factory=dict)
    tv_study_values: list[dict[str, Any]] = Field(default_factory=list)
    setup_candidate: bool = False
    setup_type: SetupType = SetupType.NONE
    direction: Direction | None = None
    entry_zone: dict[str, float] | None = None
    stop_loss: float | None = None
    targets: list[float] = Field(default_factory=list)
    invalidation: str = ""
    risk_reward: float | None = None
    conditions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
