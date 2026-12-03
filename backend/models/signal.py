"""Final validated signal envelope."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from .contracts import Action, Direction, SetupType, SignalStatus, utc_iso


class EntryZone(BaseModel):
    low: float
    high: float


class Signal(BaseModel):
    schema_version: str = "1.0"
    signal_id: str = Field(default_factory=lambda: str(uuid4()))
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str
    action: Action = Action.WAIT
    direction: Direction | None = None
    setup_type: SetupType = SetupType.NONE
    timeframe: str = "M15"
    entry_zone: EntryZone | None = None
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: list[float] = Field(default_factory=list)
    invalidation_reason: str = ""
    planned_rr: float | None = None
    five_factor_score: int = 0
    five_factor_max: int = 5
    factor_notes: list[str] = Field(default_factory=list)
    confluence_score: int = 0
    weighted_breakdown: dict[str, int] = Field(default_factory=dict)
    reasoning: str = ""
    chart_source: str = "TradingView via verified MCP tool"
    chart_data_timestamp_utc: str = Field(default_factory=utc_iso)
    data_age_seconds: float = 0.0
    status: SignalStatus = SignalStatus.NO_TRADE
    execution_mode: str = "SIGNAL_ONLY"
    rejection_reasons: list[str] = Field(default_factory=list)
    agent_summary: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_iso)
    hit_price: float | None = None
    hit_level: str | None = None
    closed_at: str | None = None
    outcome_reason: str | None = None
