"""Orchestration pipeline DAG definition and state tracker."""
from __future__ import annotations

from datetime import timedelta

from backend.models import PipelineNodeState, PipelineState, utc_iso, utc_now


PIPELINE_TOPOLOGY: list[tuple[str, str, str, list[str]]] = [
    ("tradingview_mcp", "TradingView MCP", "INFRA", []),
    ("chrome_devtools_mcp", "Chrome DevTools MCP", "INFRA", []),
    ("antigravity_engine", "Antigravity CLI Thinking Engine", "INFRA", []),
    ("market_data", "Market Data Fetch", "MARKET_DATA", ["tradingview_mcp"]),
    ("data_validation", "Data Validation", "DATA_VALIDATION", ["market_data"]),
    ("bot_01_scout", "BOT 01: Scout", "SIX_AGENTS", ["data_validation"]),
    ("bot_02_news", "BOT 02: News", "SIX_AGENTS", ["data_validation", "chrome_devtools_mcp"]),
    ("bot_03_sentiment", "BOT 03: Sentiment", "SIX_AGENTS", ["data_validation"]),
    ("bot_04_charts", "BOT 04: Charts (4H/1H/15M)", "SIX_AGENTS", ["data_validation", "bot_01_scout"]),
    ("confluence", "ICT Confluence Score", "CONFLUENCE", ["bot_01_scout", "bot_02_news", "bot_03_sentiment", "bot_04_charts"]),
    ("bot_06_decision", "BOT 06: Antigravity Decision", "SIX_AGENTS", ["confluence"]),
    ("bot_05_risk", "BOT 05: Risk Analysis", "RISK_ANALYSIS", ["bot_04_charts", "bot_06_decision"]),
    ("signal_validation", "Signal Validation", "SIGNAL_VALIDATION", ["confluence", "bot_05_risk", "bot_06_decision"]),
    ("telegram", "Telegram Dispatch", "TELEGRAM", ["signal_validation"]),
    ("dashboard", "Dashboard & Audit DB", "DASHBOARD", ["signal_validation", "telegram"]),
]


class PipelineStateTracker:
    """Maintains live orchestration node states for dashboard visualization."""

    def __init__(self, cycle_interval_seconds: int = 900):
        self.state = PipelineState(
            cycle_interval_seconds=cycle_interval_seconds,
            nodes=[
                PipelineNodeState(id=nid, label=label, stage=stage, depends_on=deps)
                for nid, label, stage, deps in PIPELINE_TOPOLOGY
            ],
        )
        self._node_map = {n.id: n for n in self.state.nodes}

    def start_cycle(self, cycle_id: str) -> None:
        self.state.cycle_id = cycle_id
        self.state.running = True
        self.state.current_stage = "INITIALIZING"
        self.state.last_cycle_started_utc = utc_iso()
        for n in self.state.nodes:
            if n.id not in {"tradingview_mcp", "chrome_devtools_mcp", "antigravity_engine"}:
                n.status = "IDLE"
                n.latency_ms = 0.0
                n.detail = "Pending in current cycle"

    def update_node(
        self,
        node_id: str,
        status: str,
        detail: str = "",
        latency_ms: float | None = None,
    ) -> None:
        node = self._node_map.get(node_id)
        if not node:
            return
        node.status = status  # type: ignore[assignment]
        node.detail = detail
        node.last_run_utc = utc_iso()
        if latency_ms is not None:
            node.latency_ms = round(latency_ms, 1)

    def finish_cycle(self) -> None:
        now = utc_now()
        self.state.running = False
        self.state.current_symbol = None
        self.state.current_stage = "IDLE"
        self.state.last_cycle_completed_utc = utc_iso(now)
        self.state.next_cycle_utc = utc_iso(now + timedelta(seconds=self.state.cycle_interval_seconds))
