"""Configuration loader and secret redaction for DDA Agent."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"

load_dotenv(PROJECT_ROOT / ".env", override=False)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else {}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


@dataclass
class Settings:
    project_root: Path = PROJECT_ROOT
    db_path: Path = field(default_factory=lambda: PROJECT_ROOT / os.getenv("DDA_DB_PATH", "dda_agent.db"))
    host: str = field(default_factory=lambda: os.getenv("DDA_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _env_int("DDA_PORT", 8001))

    # Safety invariant: always signal-only, never broker execution.
    execution_mode: str = "SIGNAL_ONLY"
    live_trading_enabled: bool = False

    # Loaded YAML configs
    symbols_cfg: dict[str, Any] = field(default_factory=lambda: _load_yaml(CONFIG_DIR / "symbols.yaml"))
    synthetics_cfg: dict[str, Any] = field(default_factory=lambda: _load_yaml(CONFIG_DIR / "synthetics.yaml"))
    risk_cfg: dict[str, Any] = field(default_factory=lambda: _load_yaml(CONFIG_DIR / "risk.yaml"))
    runtime_cfg: dict[str, Any] = field(default_factory=lambda: _load_yaml(CONFIG_DIR / "runtime.yaml"))
    signal_cfg: dict[str, Any] = field(default_factory=lambda: _load_yaml(CONFIG_DIR / "signal.yaml"))

    # TradingView CDP & MCP
    tv_cdp_host: str = field(default_factory=lambda: os.getenv("TV_CDP_HOST", "127.0.0.1"))
    tv_cdp_port: int = field(default_factory=lambda: _env_int("TV_CDP_PORT", 9222))
    tv_mcp_command: str = field(default_factory=lambda: os.getenv("TV_MCP_COMMAND", "node"))
    tv_mcp_args: list[str] = field(
        default_factory=lambda: os.getenv("TV_MCP_ARGS", "D:/claude/tradingview-mcp/src/server.js").split()
    )

    # Chrome DevTools MCP
    chrome_devtools_command: str = field(default_factory=lambda: os.getenv("CHROME_DEVTOOLS_MCP_COMMAND", "node"))
    chrome_devtools_args: list[str] = field(
        default_factory=lambda: os.getenv(
            "CHROME_DEVTOOLS_MCP_ARGS",
            r"C:/Users/forwe/AppData/Local/npm-cache/_npx/15c61037b1978c83/node_modules/chrome-devtools-mcp/build/src/bin/chrome-devtools-mcp.js --browserUrl http://127.0.0.1:9222 --no-usage-statistics",
        ).split()
    )

    # Antigravity CLI Thinking Engine
    agy_executable: str = field(
        default_factory=lambda: os.getenv("AGY_EXECUTABLE", r"C:\Users\forwe\AppData\Local\agy\bin\agy.exe")
    )
    agy_model: str = field(default_factory=lambda: os.getenv("AGY_MODEL", "gemini-4-hydrogen-low"))
    agy_timeout_seconds: int = field(default_factory=lambda: _env_int("AGY_TIMEOUT_SECONDS", 45))

    # Telegram (secrets kept only in memory/env; never serialized to API/logs)
    telegram_bot_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
    telegram_chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", "").strip())
    telegram_allowed_user_ids: list[str] = field(
        default_factory=lambda: [
            item.strip()
            for item in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split(",")
            if item.strip()
        ]
    )

    # Optional News / Sentiment API keys
    news_api_key: str = field(default_factory=lambda: os.getenv("NEWS_API_KEY", "").strip())
    sentiment_api_key: str = field(default_factory=lambda: os.getenv("SENTIMENT_API_KEY", "").strip())

    @property
    def allowed_symbols(self) -> list[str]:
        return list(self.symbols_cfg.get("allowed_symbols", [
            "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD", "XAUUSD"
        ]))

    @property
    def synthetic_indices(self) -> list[str]:
        """Deriv synthetic indices for separate analysis mode."""
        return list(self.synthetics_cfg.get("synthetic_indices", []))

    @property
    def synthetic_provider_map(self) -> dict[str, str]:
        return dict(self.synthetics_cfg.get("synthetic_provider_map", {}))

    @property
    def synthetic_pip_sizes(self) -> dict[str, float]:
        return {k: float(v) for k, v in self.synthetics_cfg.get("synthetic_pip_sizes", {}).items()}

    @property
    def volatility_specs(self) -> dict[str, int]:
        """Annual volatility percentage for each synthetic index."""
        return {k: int(v) for k, v in self.synthetics_cfg.get("volatility_specs", {}).items()}

    @property
    def provider_symbol_map(self) -> dict[str, str]:
        return dict(self.symbols_cfg.get("provider_symbol_map", {}))

    @property
    def pip_sizes(self) -> dict[str, float]:
        return {k: float(v) for k, v in self.symbols_cfg.get("pip_sizes", {}).items()}

    @property
    def tv_resolutions(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.symbols_cfg.get("tv_resolutions", {
            "H4": "240", "H1": "60", "M15": "15", "M5": "5"
        }).items()}

    @property
    def analysis_cycle_seconds(self) -> int:
        mins = int(self.runtime_cfg.get("analysis_cycle_minutes", 15))
        return max(60, mins * 60)

    @property
    def market_data_max_age_seconds(self) -> int:
        return int(self.runtime_cfg.get("market_data_max_age_seconds", 90))

    @property
    def health_check_interval_seconds(self) -> int:
        return int(self.runtime_cfg.get("health_check_interval_seconds", 30))

    def redact_secrets(self, text: str) -> str:
        """Remove any configured secret tokens from strings before logging or returning."""
        if not text:
            return text
        masked = text
        for secret in (self.telegram_bot_token, self.news_api_key, self.sentiment_api_key):
            if secret and len(secret) >= 6:
                masked = masked.replace(secret, "[REDACTED]")
        return masked

    def safe_public_config(self) -> dict[str, Any]:
        """Return non-secret configuration safe for API and dashboard display."""
        return {
            "execution_mode": self.execution_mode,
            "live_trading_enabled": False,
            "allowed_symbols": self.allowed_symbols,
            "synthetic_indices": self.synthetic_indices,
            "timeframes": self.symbols_cfg.get("timeframes", {
                "context": "H4", "structure": "H1", "confirmation": "M15", "refinement": "M5"
            }),
            "synthetic_timeframes": self.synthetics_cfg.get("synthetic_timeframes", {
                "context": "M15", "structure": "M5", "confirmation": "M1", "scalp": "S15"
            }),
            "provider_symbol_map": self.provider_symbol_map,
            "synthetic_provider_map": self.synthetic_provider_map,
            "volatility_specs": self.volatility_specs,
            "risk_policy": self.risk_cfg,
            "signal_scoring": self.signal_cfg,
            "runtime": {
                "analysis_cycle_minutes": self.runtime_cfg.get("analysis_cycle_minutes", 15),
                "market_data_max_age_seconds": self.market_data_max_age_seconds,
                "health_check_interval_seconds": self.health_check_interval_seconds,
                "closed_candle_only_for_chart_signals": self.runtime_cfg.get(
                    "closed_candle_only_for_chart_signals", True
                ),
                "cdp_endpoint": f"http://{self.tv_cdp_host}:{self.tv_cdp_port}",
                "thinking_engine": "antigravity-cli",
                "agy_model": self.agy_model,
                "telegram_configured": bool(self.telegram_bot_token),
                "telegram_allowed_user_count": len(self.telegram_allowed_user_ids),
            },
        }


def get_settings() -> Settings:
    return Settings()
