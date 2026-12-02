"""FastAPI application entrypoint with singleton orchestration lifecycle."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import ConnectionManager, create_router
from backend.config import Settings, get_settings
from backend.core import Orchestrator
from backend.database import Database, Repository


def create_app(settings: Settings | None = None, start_loops: bool = True) -> FastAPI:
    cfg = settings or get_settings()
    db = Database(cfg.db_path)
    repo = Repository(db)
    orchestrator = Orchestrator(cfg, repo)
    ws_manager = ConnectionManager()
    orchestrator.set_broadcaster(ws_manager.broadcast)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        repo.add_system_event("INFO", "System", "DDA Agent backend started in SIGNAL-ONLY mode.")
        if start_loops:
            orchestrator.start_background_loops()
        try:
            yield
        finally:
            await orchestrator.stop_background_loops()
            repo.add_system_event("INFO", "System", "DDA Agent backend shutdown cleanly.")
            db.close()

    app = FastAPI(
        title="DDA Agent Intelligence API",
        version="1.0.0",
        description="Autonomous Signal-Only Forex & Gold Intelligence Engine",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(create_router(orchestrator, ws_manager))
    app.state.orchestrator = orchestrator
    app.state.db = db
    return app


app = create_app(start_loops=True)
