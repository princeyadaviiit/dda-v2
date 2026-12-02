"""Decision, evidence packet, and deterministic risk contracts."""
from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from .contracts import Action, Direction, utc_iso


class EvidencePacket(BaseModel):
    schema_version: str = "1.0"
    packet_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    data_quality: str
    quote: dict[str, Any]
    scout: dict[str, Any]
    news: dict[str, Any]
    sentiment: dict[str, Any]
    charts: dict[str, Any]
    disagreements: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    risk_constraints: dict[str, Any] = Field(default_factory=dict)


class DecisionProposal(BaseModel):
    schema_version: str = "1.0"
    symbol: str
    as_of: str = Field(default_factory=utc_iso)
    action: Action = Action.WAIT
    direction: Direction | None = None
    setup_id: str | None = None
    entry: float | None = None
    stop_loss: float | None = None
    take_profit: list[float] = Field(default_factory=list)
    time_horizon: str = "intraday"
    confidence: float = 0.0
    confidence_meaning: str = "qualitative model confidence, not win probability"
    thesis: str = "Insufficient aligned evidence."
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    invalidations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    model_id: str = "deterministic-fallback"
    prompt_version: str = "decision-v1"
    created_at: str = Field(default_factory=utc_iso)


class RiskDecision(BaseModel):
    schema_version: str = "1.0"
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str
    approved: bool = False
    mode: Literal["signal_only", "observe"] = "signal_only"
    reason_codes: list[str] = Field(default_factory=list)
    approved_size: float = 0.0
    max_loss_estimate: float = 0.0
    planned_rr: float | None = None
    spread_pips: float | None = None
    exposure_after: float = 0.0
    checked_at: str = Field(default_factory=utc_iso)
    ruleset_version: str = "risk-v1.0"
