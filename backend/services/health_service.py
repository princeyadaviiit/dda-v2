"""Independent Health Monitoring Service across all DDA Agent subsystems."""
from __future__ import annotations

from typing import Any

from backend.adapters import ChromeDevToolsMCPClient, NT2Client, TradingViewMCPClient
from backend.config import Settings
from backend.database import Repository
from backend.models import SystemHealth, utc_iso
from .ai_reasoning_worker import AIReasoningWorker
from .execution_gateway import ExecutionGateway
from .telegram_service import TelegramService


class HealthService:
    """Probes all dependencies independently without restarting healthy services."""

    def __init__(
        self,
        settings: Settings,
        repo: Repository,
        tv_client: TradingViewMCPClient,
        cd_client: ChromeDevToolsMCPClient,
        nt2_client: NT2Client,
        ai_worker: AIReasoningWorker,
        telegram: TelegramService,
        execution_gateway: ExecutionGateway,
    ):
        self.settings = settings
        self.repo = repo
        self.tv_client = tv_client
        self.cd_client = cd_client
        self.nt2_client = nt2_client
        self.ai_worker = ai_worker
        self.telegram = telegram
        self.execution_gateway = execution_gateway
        self._last_health: SystemHealth | None = None

    async def run_probe(self) -> SystemHealth:
        tv_status = await self.tv_client.probe()
        cd_status = await self.cd_client.probe()
        nt2_status = await self.nt2_client.probe()
        cdp_ok, _, _ = await self.tv_client.check_cdp()

        snapshots = self.repo.get_market_snapshots()
        freshest_ts = max((s["updated_at"] for s in snapshots), default=None)
        max_age = max((float(s.get("data_age_seconds", 0.0)) for s in snapshots), default=None)

        overall = "HEALTHY"
        if not tv_status.connected or not cdp_ok:
            overall = "UNHEALTHY"
        elif not cd_status.connected or nt2_status.status in {"NOT_INSTALLED", "UNAVAILABLE"}:
            overall = "DEGRADED"

        health = SystemHealth(
            overall_status=overall,  # type: ignore[arg-type]
            execution_mode=self.execution_gateway.MODE,
            broker_execution_enabled=self.execution_gateway.EXECUTION_ENABLED,
            checked_at_utc=utc_iso(),
            cdp_connected=cdp_ok,
            cdp_url=f"http://{self.settings.tv_cdp_host}:{self.settings.tv_cdp_port}",
            tradingview_mcp=tv_status,
            chrome_devtools_mcp=cd_status,
            nt2=nt2_status,
            antigravity_cli=self.ai_worker.get_status(),
            telegram=self.telegram.get_status(),
            database={"path": self.settings.db_path.name, "mode": "SQLite WAL", "status": "OK"},
            data_freshness={
                "tracked_symbols": len(snapshots),
                "expected_symbols": len(self.settings.allowed_symbols),
                "last_update_utc": freshest_ts,
                "max_data_age_seconds": max_age,
                "threshold_seconds": self.settings.market_data_max_age_seconds,
            },
        )
        self._last_health = health
        return health

    def get_latest(self) -> SystemHealth | None:
        return self._last_health
