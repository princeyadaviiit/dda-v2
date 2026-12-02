"""Telegram Notification & Authenticated Command Service (durable outbox + backoff)."""
from __future__ import annotations

import asyncio
from typing import Any, Callable, Coroutine
from uuid import uuid4

import httpx

from backend.config import Settings
from backend.database import Repository
from backend.models import Signal, SignalStatus, utc_iso


class TelegramService:
    """Real Telegram Bot API client with durable outbox; never fakes delivery when unconfigured."""

    def __init__(self, settings: Settings, repo: Repository):
        self.settings = settings
        self.repo = repo
        self.enabled = bool(settings.runtime_cfg.get("telegram", {}).get("enabled", True))
        self.configured = bool(settings.telegram_bot_token and settings.telegram_chat_id)
        self._last_update_id: int = 0
        self._last_error: str | None = (
            None if self.configured else "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured in .env"
        )
        self._last_sent_utc: str | None = None

    def format_signal_markdown(self, signal: Signal) -> str:
        header = (
            f"*DDA AGENT — {signal.action.value} {signal.symbol}* ({signal.timeframe})\n"
            f"_SIGNAL ONLY — BROKER EXECUTION DISABLED_\n"
        )
        if signal.status == SignalStatus.ACTIVE and signal.direction:
            tp_str = ", ".join(str(x) for x in signal.take_profit) or "N/A"
            zone_str = (
                f"{signal.entry_zone.low} - {signal.entry_zone.high}"
                if signal.entry_zone
                else str(signal.entry_price)
            )
            return (
                f"{header}"
                f"Direction: `{signal.direction.value}` | Setup: `{signal.setup_type.value}`\n"
                f"Entry Zone: `{zone_str}`\n"
                f"Stop Loss: `{signal.stop_loss}`\n"
                f"Take Profit: `{tp_str}` | Planned R:R: `{signal.planned_rr}`\n"
                f"Scores: 5-Factor `{signal.five_factor_score}/5` | Confluence `{signal.confluence_score}/100`\n"
                f"Invalidation: {signal.invalidation_reason}\n"
                f"Reasoning: {signal.reasoning[:260]}\n"
                f"Source: {signal.chart_source} | UTC: `{signal.chart_data_timestamp_utc}`"
            )
        reasons = ", ".join(signal.rejection_reasons) or signal.status.value
        return (
            f"{header}"
            f"Status: `{signal.status.value}` ({reasons})\n"
            f"Confluence: `{signal.confluence_score}/100` | 5-Factor: `{signal.five_factor_score}/5`\n"
            f"Note: {signal.reasoning[:220]}\n"
            f"UTC: `{signal.chart_data_timestamp_utc}`"
        )

    async def send_message(self, event_type: str, symbol: str, markdown_body: str) -> dict[str, Any]:
        msg_id = str(uuid4())
        chat_id = self.settings.telegram_chat_id
        safe_body = self.settings.redact_secrets(markdown_body)

        if not self.configured:
            self.repo.enqueue_telegram(msg_id, event_type, symbol, "", safe_body, "UNCONFIGURED")
            return {"message_id": msg_id, "status": "UNCONFIGURED", "error": self._last_error}

        self.repo.enqueue_telegram(msg_id, event_type, symbol, chat_id, safe_body, "QUEUED")
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"

        for attempt in range(1, 4):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        url,
                        json={"chat_id": chat_id, "text": safe_body, "parse_mode": "Markdown"},
                    )
                if resp.status_code == 200 and resp.json().get("ok"):
                    now = utc_iso()
                    self._last_sent_utc = now
                    self._last_error = None
                    self.repo.update_telegram_status(msg_id, "SENT", attempt, "", now)
                    return {"message_id": msg_id, "status": "SENT"}
                err_txt = f"Telegram API HTTP {resp.status_code}"
                self._last_error = err_txt
                self.repo.update_telegram_status(msg_id, "RETRYING" if attempt < 3 else "FAILED", attempt, err_txt)
            except Exception as exc:
                err_txt = self.settings.redact_secrets(str(exc))
                self._last_error = err_txt
                self.repo.update_telegram_status(msg_id, "RETRYING" if attempt < 3 else "FAILED", attempt, err_txt)
            await asyncio.sleep(2**attempt)

        return {"message_id": msg_id, "status": "FAILED", "error": self._last_error}

    async def dispatch_signal(self, signal: Signal) -> dict[str, Any]:
        # Only dispatch actionable BUY/SELL or explicit REJECTED vetoes to avoid noise on routine NO_TRADE
        if signal.status == SignalStatus.NO_TRADE:
            return {"status": "SKIPPED_NO_TRADE"}
        body = self.format_signal_markdown(signal)
        event_type = "SIGNAL_ACTIVE" if signal.status == SignalStatus.ACTIVE else "SIGNAL_REJECTED"
        return await self.send_message(event_type, signal.symbol, body)

    async def poll_commands(
        self,
        handlers: dict[str, Callable[[], Coroutine[Any, Any, str]]],
    ) -> list[dict[str, str]]:
        """Poll authorized Telegram operator commands (/status, /scan, /pause, /kill, /help)."""
        if not self.configured:
            return []
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/getUpdates"
        allowed = set(self.settings.telegram_allowed_user_ids)
        processed: list[dict[str, str]] = []
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params={"offset": self._last_update_id + 1, "timeout": 1})
            if resp.status_code != 200:
                return []
            updates = resp.json().get("result", [])
            for upd in updates:
                uid = int(upd.get("update_id", 0))
                if uid > self._last_update_id:
                    self._last_update_id = uid
                msg = upd.get("message") or {}
                user_id = str((msg.get("from") or {}).get("id", ""))
                text = str(msg.get("text", "")).strip()
                if not text.startswith("/"):
                    continue
                if allowed and user_id not in allowed:
                    self.repo.add_system_event(
                        "WARNING",
                        "TelegramService",
                        f"Rejected unauthorized Telegram command from user_id={user_id}",
                    )
                    continue
                cmd = text.split()[0].lower()
                if cmd in handlers:
                    reply = await handlers[cmd]()
                    await self.send_message("COMMAND_REPLY", "SYSTEM", reply)
                    processed.append({"user_id": user_id, "command": cmd})
        except Exception as exc:
            self._last_error = self.settings.redact_secrets(str(exc))
        return processed

    def get_status(self) -> dict[str, Any]:
        outbox = self.repo.get_telegram_outbox(limit=50)
        return {
            "enabled": self.enabled,
            "configured": self.configured,
            "status": "OPERATIONAL" if (self.configured and not self._last_error) else (
                "UNCONFIGURED" if not self.configured else "DEGRADED"
            ),
            "allowed_user_count": len(self.settings.telegram_allowed_user_ids),
            "last_sent_utc": self._last_sent_utc,
            "last_error": self._last_error,
            "sent_count": sum(1 for m in outbox if m["status"] == "SENT"),
            "queued_or_unconfigured_count": sum(1 for m in outbox if m["status"] in {"QUEUED", "UNCONFIGURED"}),
            "failed_count": sum(1 for m in outbox if m["status"] == "FAILED"),
        }
