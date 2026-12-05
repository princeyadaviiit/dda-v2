"""Volume Profile fetcher for TradingView MCP integration."""
from __future__ import annotations

from typing import Any

from backend.adapters import TradingViewMCPClient
from backend.database import Repository


class VolumeProfileFetcher:
    """Fetches and caches Volume Profile data from TradingView MCP."""

    def __init__(self, tv_client: TradingViewMCPClient, repo: Repository):
        self.tv_client = tv_client
        self.repo = repo

    async def fetch_volume_profile(self, tv_symbol: str, symbol: str, timeframe: str = "H1") -> dict[str, Any] | None:
        """
        Fetch Volume Profile for a symbol from TradingView.

        Returns dict with poc_price, vah_price, val_price, volume_nodes.
        """
        try:
            # First, check if we have recent cached data (last 2 hours)
            cached = self.repo.get_latest_volume_profile(symbol, timeframe)
            if cached:
                # Volume Profile doesn't change rapidly - cache for 2 hours
                from datetime import datetime, timedelta
                from backend.models import utc_now
                captured_at = datetime.fromisoformat(cached["captured_at"].replace("Z", "+00:00"))
                age = (utc_now() - captured_at).total_seconds()
                if age < 7200:  # 2 hours
                    return {
                        "timeframe": timeframe,
                        "poc_price": cached["poc_price"],
                        "vah_price": cached["vah_price"],
                        "val_price": cached["val_price"],
                        "volume_nodes": cached.get("volume_nodes", []),
                        "captured_at": cached["captured_at"],
                    }

            # Fetch fresh Volume Profile from TradingView
            # Try to get Volume Profile indicator data from study_values
            study_data = await self.tv_client._client.call_tool("data_get_study_values", {})

            if not study_data.get("success", False):
                return None

            studies = study_data.get("studies", [])

            # Look for Volume Profile indicator
            vp_study = None
            for study in studies:
                name = str(study.get("name", "")).lower()
                if "volume profile" in name or "vol profile" in name or "vp" in name:
                    vp_study = study
                    break

            if not vp_study:
                # Volume Profile indicator not on chart
                return None

            # Extract POC, VAH, VAL from study values
            values = vp_study.get("values", {})
            poc_price = float(values.get("POC", 0.0) or values.get("poc", 0.0) or 0.0)
            vah_price = float(values.get("VAH", 0.0) or values.get("vah", 0.0) or 0.0)
            val_price = float(values.get("VAL", 0.0) or values.get("val", 0.0) or 0.0)

            if poc_price == 0.0 or vah_price == 0.0 or val_price == 0.0:
                # Invalid VP data
                return None

            # Build volume nodes if available
            volume_nodes: list[dict[str, float]] = []
            # TradingView VP may not expose individual nodes via MCP, so we approximate
            # with POC/VAH/VAL as key levels
            volume_nodes = [
                {"price": val_price, "volume": 1.0, "type": "VAL"},
                {"price": poc_price, "volume": 3.0, "type": "POC"},
                {"price": vah_price, "volume": 1.0, "type": "VAH"},
            ]

            # Cache the result
            self.repo.save_volume_profile(
                symbol=symbol,
                timeframe=timeframe,
                poc_price=poc_price,
                vah_price=vah_price,
                val_price=val_price,
                volume_nodes=volume_nodes,
            )

            return {
                "timeframe": timeframe,
                "poc_price": poc_price,
                "vah_price": vah_price,
                "val_price": val_price,
                "volume_nodes": volume_nodes,
            }

        except Exception as exc:
            self.repo.add_system_event(
                "WARNING",
                "VolumeProfileFetcher",
                f"Failed to fetch Volume Profile for {symbol}: {exc}"
            )
            return None
