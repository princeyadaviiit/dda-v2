"""System health, MCP, NT-2, orchestration pipeline, and log models."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from .contracts import utc_iso


class MCPServerStatus(BaseModel):
    name: str
    configured: bool = False
    connected: bool = False
    status: Literal["CONNECTED", "DEGRADED", "DISCONNECTED", "UNCONFIGURED"] = "DISCONNECTED"
    tool_count: int = 0
    tools: list[str] = Field(default_factory=list)
    last_checked_utc: str = Field(default_factory=utc_iso)
    last_error: str | None = None
    command: str = ""


class NT2Status(BaseModel):
    configured: bool = False
    running: bool = False
    status: Literal["OPERATIONAL", "DEGRADED", "UNAVAILABLE", "NOT_INSTALLED"] = "NOT_INSTALLED"
    interface_type: str = "none"
    dat_file_present: bool = False
    dat_file_error: str = "No project .dat configuration file found on host."
    last_checked_utc: str = Field(default_factory=utc_iso)
    detail: str = "No NT-2 binary, service, or endpoint found on host. Not simulated."


class PipelineNodeState(BaseModel):
    id: str
    label: str
    stage: str
    status: Literal["IDLE", "RUNNING", "SUCCESS", "WARN", "ERROR", "UNAVAILABLE", "SKIPPED"] = "IDLE"
    depends_on: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    last_run_utc: str | None = None
    detail: str = ""


class PipelineState(BaseModel):
    cycle_id: str | None = None
    current_symbol: str | None = None
    current_stage: str = "IDLE"
    running: bool = False
    paused: bool = False
    kill_switch_active: bool = False
    last_cycle_started_utc: str | None = None
    last_cycle_completed_utc: str | None = None
    next_cycle_utc: str | None = None
    cycle_interval_seconds: int = 900
    nodes: list[PipelineNodeState] = Field(default_factory=list)


class SystemHealth(BaseModel):
    overall_status: Literal["HEALTHY", "DEGRADED", "UNHEALTHY"] = "DEGRADED"
    execution_mode: str = "SIGNAL_ONLY"
    broker_execution_enabled: bool = False
    checked_at_utc: str = Field(default_factory=utc_iso)
    cdp_connected: bool = False
    cdp_url: str = "http://127.0.0.1:9222"
    tradingview_mcp: MCPServerStatus
    chrome_devtools_mcp: MCPServerStatus
    nt2: NT2Status
    antigravity_cli: dict[str, Any] = Field(default_factory=dict)
    telegram: dict[str, Any] = Field(default_factory=dict)
    database: dict[str, Any] = Field(default_factory=dict)
    data_freshness: dict[str, Any] = Field(default_factory=dict)
