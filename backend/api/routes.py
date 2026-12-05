"""FastAPI REST & WebSocket API routes (zero secrets exposed)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from backend.core import Orchestrator
from backend.models import utc_iso
from .websocket import ConnectionManager


class ToggleRequest(BaseModel):
    enabled: bool


class TradingModeRequest(BaseModel):
    mode: str  # "REAL_MARKETS" or "SYNTHETIC_INDICES"


class SymbolSelectionRequest(BaseModel):
    symbols: list[str]


def create_router(orchestrator: Orchestrator, ws_manager: ConnectionManager) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/health")
    async def get_health() -> dict[str, Any]:
        health = orchestrator.health_service.get_latest()
        if health is None:
            health = await orchestrator.health_service.run_probe()
        return health.model_dump()

    @router.post("/health/probe")
    async def run_health_probe() -> dict[str, Any]:
        health = await orchestrator.health_service.run_probe()
        orchestrator._sync_infra_nodes(health)
        return health.model_dump()

    @router.get("/overview")
    async def get_overview() -> dict[str, Any]:
        health = orchestrator.health_service.get_latest()
        if health is None:
            health = await orchestrator.health_service.run_probe()
        snapshots = orchestrator.repo.get_market_snapshots()
        signals = orchestrator.repo.get_signals(limit=25)
        events = orchestrator.repo.get_system_events(limit=30)

        trading_mode = orchestrator.repo.get_state("trading_mode", "REAL_MARKETS")

        if trading_mode == "SYNTHETIC_INDICES":
            selected_symbols = orchestrator.repo.get_selected_symbols(orchestrator.settings.synthetic_indices)
        else:
            selected_symbols = orchestrator.repo.get_selected_symbols(orchestrator.settings.allowed_symbols)

        return {
            "timestamp_utc": utc_iso(),
            "execution_mode": "SIGNAL_ONLY",
            "broker_execution_enabled": False,
            "kill_switch_active": orchestrator.repo.get_kill_switch(),
            "paused": orchestrator.is_paused(),
            "system_active": orchestrator.repo.get_system_active(),
            "trading_mode": trading_mode,
            "selected_symbols": selected_symbols,
            "health": health.model_dump(),
            "pipeline": orchestrator.tracker.state.model_dump(),
            "markets": snapshots,
            "signals": signals,
            "events": events,
            "config": orchestrator.settings.safe_public_config(),
        }

    @router.get("/markets")
    async def get_markets() -> dict[str, Any]:
        selected_symbols = orchestrator.repo.get_selected_symbols(orchestrator.settings.allowed_symbols)
        return {
            "allowed_symbols": orchestrator.settings.allowed_symbols,
            "selected_symbols": selected_symbols,
            "provider_symbol_map": orchestrator.settings.provider_symbol_map,
            "snapshots": orchestrator.repo.get_market_snapshots(),
            "timestamp_utc": utc_iso(),
        }

    @router.get("/markets/{symbol}/ohlcv")
    async def get_market_ohlcv(symbol: str, timeframe: str = Query("M15"), limit: int = Query(100, ge=5, le=300)) -> dict[str, Any]:
        sym = symbol.upper()
        if sym not in orchestrator.settings.allowed_symbols:
            raise HTTPException(status_code=404, detail=f"Symbol {sym} not in allowlist")
        tf = timeframe.upper()
        if tf not in {"H4", "H1", "M15", "M5"}:
            raise HTTPException(status_code=400, detail=f"Invalid timeframe {tf}")
        bars = orchestrator.repo.get_candles(sym, tf, limit=limit)
        return {"symbol": sym, "timeframe": tf, "count": len(bars), "bars": bars}

    @router.get("/signals")
    async def get_signals(limit: int = Query(100, ge=1, le=500), status: str = Query("ALL"), symbol: str | None = Query(None)) -> dict[str, Any]:
        items = orchestrator.repo.get_signals(limit=limit, status=status, symbol=symbol.upper() if symbol else None)
        return {"count": len(items), "signals": items, "timestamp_utc": utc_iso()}

    @router.get("/agents")
    async def get_agents(limit: int = Query(60, ge=1, le=200), symbol: str | None = Query(None)) -> dict[str, Any]:
        runs = orchestrator.repo.get_recent_agent_runs(limit=limit, symbol=symbol.upper() if symbol else None)
        latest_by_agent: dict[str, Any] = {}
        for r in runs:
            name = r["agent_name"]
            if name not in latest_by_agent:
                latest_by_agent[name] = r
        return {"latest_by_agent": latest_by_agent, "runs": runs, "timestamp_utc": utc_iso()}

    @router.get("/orchestration/pipeline")
    async def get_pipeline() -> dict[str, Any]:
        return {
            "state": orchestrator.tracker.state.model_dump(),
            "history": orchestrator.repo.get_pipeline_runs(limit=20),
        }

    @router.get("/mcp/status")
    async def get_mcp_status() -> dict[str, Any]:
        return {
            "tradingview_mcp": orchestrator.tv_client.get_cached_status().model_dump(),
            "chrome_devtools_mcp": orchestrator.cd_client.get_cached_status().model_dump(),
            "chrome_diagnostics": orchestrator.cd_client.get_last_diagnostics(),
            "antigravity_cli": orchestrator.ai_worker.get_status().model_dump(),
            "timestamp_utc": utc_iso(),
        }

    @router.get("/ai-worker")
    async def get_ai_worker() -> dict[str, Any]:
        return {
            "status": orchestrator.ai_worker.get_status().model_dump(),
            "jobs": orchestrator.repo.get_ai_jobs(limit=50),
        }

    @router.get("/telegram")
    async def get_telegram() -> dict[str, Any]:
        return {
            "status": orchestrator.telegram.get_status(),
            "outbox": orchestrator.repo.get_telegram_outbox(limit=50),
        }

    @router.get("/logs")
    async def get_logs(limit: int = Query(100, ge=1, le=500), level: str = Query("ALL"), module: str = Query("ALL")) -> dict[str, Any]:
        events = orchestrator.repo.get_system_events(limit=limit, level=level, module=module)
        return {"count": len(events), "events": events, "timestamp_utc": utc_iso()}

    @router.get("/config")
    async def get_config() -> dict[str, Any]:
        cfg = dict(orchestrator.settings.safe_public_config())
        cfg["selected_symbols"] = orchestrator.repo.get_selected_symbols(orchestrator.settings.allowed_symbols)
        return cfg

    @router.post("/symbols/selection")
    async def update_symbol_selection(body: SymbolSelectionRequest) -> dict[str, Any]:
        allowed = orchestrator.settings.allowed_symbols
        unknown = [s for s in body.symbols if s.upper() not in set(allowed)]
        if unknown:
            raise HTTPException(status_code=400, detail=f"Symbols not in allowlist: {', '.join(unknown)}")
        selected = orchestrator.repo.set_selected_symbols(body.symbols, allowed)
        orchestrator.repo.add_system_event(
            "INFO",
            "Dashboard",
            f"Analysis pair selection updated ({len(selected)}/{len(allowed)}): {', '.join(selected) if selected else 'NONE'}",
        )
        await ws_manager.broadcast(
            {"type": "selection_updated", "timestamp": utc_iso(), "payload": {"selected_symbols": selected}}
        )
        return {"selected_symbols": selected, "allowed_symbols": allowed, "timestamp_utc": utc_iso()}

    @router.post("/scan")
    async def trigger_scan(blocking: bool = Query(False)) -> dict[str, Any]:
        if blocking:
            return await orchestrator.run_full_cycle(trigger_source="MANUAL", force=True)
        orchestrator.trigger_immediate_scan()
        return {"status": "TRIGGERED", "timestamp_utc": utc_iso()}

    @router.post("/kill-switch")
    async def toggle_kill_switch(body: ToggleRequest) -> dict[str, Any]:
        orchestrator.repo.set_kill_switch(body.enabled)
        orchestrator.tracker.state.kill_switch_active = body.enabled
        orchestrator.repo.add_system_event(
            "WARNING" if body.enabled else "INFO",
            "RiskGate",
            f"Emergency Kill Switch set to {body.enabled}",
        )
        return {"kill_switch_active": body.enabled, "timestamp_utc": utc_iso()}

    @router.post("/pause")
    async def toggle_pause(body: ToggleRequest) -> dict[str, Any]:
        orchestrator.set_paused(body.enabled)
        return {"paused": orchestrator.is_paused(), "timestamp_utc": utc_iso()}

    @router.post("/system-active")
    async def toggle_system_active(body: ToggleRequest) -> dict[str, Any]:
        """Manual start/stop control for trading system."""
        orchestrator.repo.set_system_active(body.enabled)
        orchestrator.repo.add_system_event(
            "INFO",
            "API",
            f"System {'STARTED' if body.enabled else 'STOPPED'} via manual control.",
        )
        # If starting system, trigger immediate scan
        if body.enabled:
            orchestrator.trigger_immediate_scan()
        return {"system_active": body.enabled, "timestamp_utc": utc_iso()}

    @router.post("/trading-mode")
    async def set_trading_mode(body: TradingModeRequest) -> dict[str, Any]:
        """Switch between REAL_MARKETS and SYNTHETIC_INDICES analysis modes."""
        mode = body.mode.upper()
        if mode not in {"REAL_MARKETS", "SYNTHETIC_INDICES"}:
            raise HTTPException(status_code=400, detail="Invalid mode. Use REAL_MARKETS or SYNTHETIC_INDICES")

        orchestrator.repo.set_state("trading_mode", mode)
        orchestrator.repo.add_system_event(
            "INFO",
            "API",
            f"Trading mode switched to {mode}",
        )

        # Clear selected symbols when switching modes
        orchestrator.repo.set_state("selected_symbols", "[]")

        return {"trading_mode": mode, "timestamp_utc": utc_iso()}

    @router.websocket("/ws/live")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await ws_manager.connect(websocket)
        try:
            await websocket.send_json(
                {"type": "snapshot", "timestamp": utc_iso(), "payload": orchestrator.tracker.state.model_dump()}
            )
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(websocket)
        except Exception:
            ws_manager.disconnect(websocket)

    return router
