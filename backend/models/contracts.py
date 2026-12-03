"""Canonical data contracts and enums for DDA Agent."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    """Format a datetime as strict UTC ISO 8601 string."""
    val = dt or utc_now()
    if val.tzinfo is None:
        val = val.replace(tzinfo=timezone.utc)
    return val.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Instrument(str, Enum):
    EURUSD = "EURUSD"
    GBPUSD = "GBPUSD"
    USDJPY = "USDJPY"
    USDCHF = "USDCHF"
    AUDUSD = "AUDUSD"
    USDCAD = "USDCAD"
    NZDUSD = "NZDUSD"
    XAUUSD = "XAUUSD"


class Timeframe(str, Enum):
    H4 = "H4"
    H1 = "H1"
    M15 = "M15"
    M5 = "M5"


class Direction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class Action(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    WAIT = "WAIT"
    SKIP = "SKIP"


class SetupType(str, Enum):
    TREND_PULLBACK = "trend_pullback"
    BREAKOUT_RETEST = "breakout_retest"
    RANGE_REVERSAL = "range_reversal"
    ICT_SWEEP_OB_FVG = "ict_sweep_ob_fvg"
    NONE = "none"


class DataQuality(str, Enum):
    OK = "OK"
    STALE = "STALE"
    MISSING = "MISSING"
    OUT_OF_ORDER = "OUT_OF_ORDER"
    DUPLICATE = "DUPLICATE"
    INVALID_PRICE = "INVALID_PRICE"
    SPREAD_TOO_WIDE = "SPREAD_TOO_WIDE"
    PROVIDER_DISCONNECTED = "PROVIDER_DISCONNECTED"
    UNKNOWN_SYMBOL = "UNKNOWN_SYMBOL"


class SignalStatus(str, Enum):
    ACTIVE = "ACTIVE"
    NO_TRADE = "NO_TRADE"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    TP_HIT = "TP_HIT"
    SL_HIT = "SL_HIT"
    TARGET_1_HIT = "TARGET_1_HIT"
    STOP_HIT = "STOP_HIT"
    INVALIDATED = "INVALIDATED"


class EventEnvelope(BaseModel):
    schema_version: str = "1.0"
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    created_at: str = Field(default_factory=utc_iso)
    source: str
    symbol: str
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))
    payload: dict[str, Any] = Field(default_factory=dict)
