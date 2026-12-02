"""TradingView MCP adapter connecting to D:\\claude\\tradingview-mcp over stdio + CDP probe."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import httpx

from backend.config import Settings
from backend.models import MCPServerStatus, utc_iso
from .mcp_stdio_client import PersistentMCPClient


class TradingViewMCPClient:
    """Serialized, resilient TradingView MCP bridge."""

    def __init__(self, settings: Settings):
        self.settings = settings
        tv_cfg = settings.runtime_cfg.get("tradingview_mcp", {})
        self.timeout_seconds = float(tv_cfg.get("timeout_seconds", 25))
        self.cdp_host = str(tv_cfg.get("cdp_host", settings.tv_cdp_host))
        self.cdp_port = int(tv_cfg.get("cdp_port", settings.tv_cdp_port))

        script_exists = any(Path(a).exists() for a in settings.tv_mcp_args if a.endswith(".js"))
        self.configured = script_exists
        self._client = PersistentMCPClient(
            name="tradingview",
            command=settings.tv_mcp_command,
            args=settings.tv_mcp_args,
            timeout_seconds=self.timeout_seconds,
        )
        self._chart_lock = asyncio.Lock()
        self._last_status: MCPServerStatus = MCPServerStatus(
            name="tradingview",
            configured=self.configured,
            connected=False,
            status="DISCONNECTED" if self.configured else "UNCONFIGURED",
            command=f"{settings.tv_mcp_command} {' '.join(settings.tv_mcp_args)}",
        )

    async def check_cdp(self) -> tuple[bool, list[dict[str, Any]], str | None]:
        """Probe Chrome CDP HTTP endpoint on loopback 127.0.0.1:9222."""
        url = f"http://{self.cdp_host}:{self.cdp_port}/json/list"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return False, [], f"CDP HTTP {resp.status_code}"
                targets = resp.json()
                tv_pages = [
                    t for t in targets
                    if isinstance(t, dict)
                    and t.get("type") == "page"
                    and "tradingview" in str(t.get("url", "")).lower()
                ]
                return len(tv_pages) > 0, tv_pages, None if tv_pages else "CDP reachable, no TradingView chart tab open"
        except Exception as exc:
            return False, [], f"CDP unreachable at {url}: {exc}"

    async def probe(self) -> MCPServerStatus:
        """Discover TradingView MCP tools and verify live chart connectivity."""
        if not self.configured:
            self._last_status = MCPServerStatus(
                name="tradingview",
                configured=False,
                connected=False,
                status="UNCONFIGURED",
                last_error="TradingView MCP entrypoint script not found.",
                command=f"{self.settings.tv_mcp_command} {' '.join(self.settings.tv_mcp_args)}",
            )
            return self._last_status

        cdp_ok, _, cdp_err = await self.check_cdp()
        tools: list[str] = []
        last_error: str | None = cdp_err
        connected = False
        status = "DISCONNECTED"

        try:
            tools = await self._client.list_tools()
            if cdp_ok:
                async with self._chart_lock:
                    health = await self._client.call_tool("tv_health_check", {})
                if health.get("success") and health.get("cdp_connected"):
                    connected = True
                    status = "CONNECTED"
                    last_error = None
                else:
                    status = "DEGRADED"
                    last_error = str(health.get("error") or "tv_health_check returned disconnected")
            else:
                status = "DEGRADED" if tools else "DISCONNECTED"
        except Exception as exc:
            last_error = str(exc)
            status = "DISCONNECTED"

        self._last_status = MCPServerStatus(
            name="tradingview",
            configured=True,
            connected=connected,
            status=status,  # type: ignore[arg-type]
            tool_count=len(tools),
            tools=tools,
            last_checked_utc=utc_iso(),
            last_error=last_error,
            command=f"{self.settings.tv_mcp_command} {' '.join(self.settings.tv_mcp_args)}",
        )
        return self._last_status

    def get_cached_status(self) -> MCPServerStatus:
        return self._last_status

    async def fetch_symbol_bundle(
        self,
        tv_symbol: str,
        resolutions: dict[str, str],
        bars_by_tf: dict[str, int],
    ) -> dict[str, Any]:
        """Switch chart symbol sequentially and pull quote, H4/H1/M15 OHLCV bars, and study values."""
        async with self._chart_lock:
            set_sym = await self._client.call_tool("chart_set_symbol", {"symbol": tv_symbol})
            if not set_sym.get("success", False):
                raise RuntimeError(f"chart_set_symbol failed for {tv_symbol}: {set_sym}")

            candles_by_tf: dict[str, list[dict[str, Any]]] = {}
            quote_data: dict[str, Any] = {}
            study_values: list[dict[str, Any]] = []

            for tf_name in ("H4", "H1", "M15"):
                tv_res = resolutions.get(tf_name)
                if not tv_res:
                    continue
                set_tf = await self._client.call_tool("chart_set_timeframe", {"timeframe": tv_res})
                if not set_tf.get("success", False):
                    raise RuntimeError(f"chart_set_timeframe({tv_res}) failed for {tv_symbol}: {set_tf}")

                count = int(bars_by_tf.get(tf_name, 80))
                ohlcv = await self._client.call_tool("data_get_ohlcv", {"count": count, "summary": False})
                if not ohlcv.get("success", False):
                    raise RuntimeError(f"data_get_ohlcv({tf_name}) failed for {tv_symbol}: {ohlcv}")
                candles_by_tf[tf_name] = list(ohlcv.get("bars", []))

                if tf_name == "M15":
                    q_res = await self._client.call_tool("quote_get", {})
                    if q_res.get("success", False):
                        quote_data = q_res
                    s_res = await self._client.call_tool("data_get_study_values", {})
                    if s_res.get("success", False):
                        study_values = list(s_res.get("studies", []))

            return {
                "tv_symbol": tv_symbol,
                "quote": quote_data,
                "candles": candles_by_tf,
                "studies": study_values,
                "retrieved_at_utc": utc_iso(),
            }

    async def close(self) -> None:
        await self._client.close()
