"""Market candle and quote contracts."""
from __future__ import annotations

from pydantic import BaseModel, Field

from .contracts import DataQuality, Timeframe, utc_iso


class NormalizedCandle(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    timeframe: Timeframe
    open_time: str
    close_time: str
    open: float
    high: float
    low: float
    close: float
    tick_volume: float = 0.0
    is_closed: bool = True
    provider_timestamp: str
    received_at: str = Field(default_factory=utc_iso)
    source_tool: str = "tradingview:data_get_ohlcv"
    exchange_or_feed: str = "TradingView"


class QuoteSnapshot(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    chart_symbol: str
    exchange: str = ""
    last: float
    bid: float | None = None
    ask: float | None = None
    spread_pips: float | None = None
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    volume: float = 0.0
    provider_timestamp: str
    received_at: str = Field(default_factory=utc_iso)
    data_age_seconds: float = 0.0
    data_quality: DataQuality = DataQuality.OK
    source_tool: str = "tradingview:quote_get"
