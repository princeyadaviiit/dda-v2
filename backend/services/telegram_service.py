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

    _SETUP_LABELS = {
        "trend_pullback": "Trend Pullback",
        "breakout_retest": "Breakout Retest",
        "range_reversal": "Range Reversal",
        "ict_sweep_ob_fvg": "ICT Sweep + OB/FVG",
        "none": "None",
    }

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

    @staticmethod
    def _clean_md(text: str) -> str:
        """Sanitize dynamic text so Telegram legacy Markdown parsing never breaks."""
        cleaned = str(text or "")
        for ch in ("*", "_", "`", "[", "]"):
            cleaned = cleaned.replace(ch, " ")
        return " ".join(cleaned.split())

    @staticmethod
    def _fmt_price(symbol: str, value: float | None) -> str:
        if value is None:
            return "N/A"
        decimals = 3 if symbol in {"USDJPY", "XAUUSD"} else 5
        return f"{float(value):.{decimals}f}"

    @staticmethod
    def _fmt_utc_short(ts: str | None) -> str:
        if not ts:
            return utc_iso().replace("T", " ").replace("Z", " UTC")
        return ts.replace("T", " ").replace("Z", " UTC")

    def format_signal_markdown(self, signal: Signal) -> str:
        sym = signal.symbol
        if signal.status == SignalStatus.ACTIVE and signal.direction:
            badge = "🟢" if signal.direction.value == "BUY" else "🔴"
            setup_label = self._SETUP_LABELS.get(signal.setup_type.value, signal.setup_type.value)
            entry_str = self._fmt_price(sym, signal.entry_price)
            if signal.entry_zone:
                low_s = self._fmt_price(sym, signal.entry_zone.low)
                high_s = self._fmt_price(sym, signal.entry_zone.high)
                if low_s != high_s:
                    entry_str = f"{entry_str} ({low_s} - {high_s})"

            sl_str = self._fmt_price(sym, signal.stop_loss)
            tp_lines = "\n".join(
                f"  • TP{idx}: {self._fmt_price(sym, tp)}"
                for idx, tp in enumerate(signal.take_profit[:3], start=1)
            )
            if not tp_lines:
                tp_lines = "  • N/A"

            rr_str = f"1:{signal.planned_rr}" if signal.planned_rr else "N/A"
            why_raw = self._clean_md(signal.reasoning)
            if len(why_raw) > 150:
                why_clean = why_raw[:150].rsplit(" ", 1)[0].rstrip(",.;:") + "..."
            else:
                why_clean = why_raw
            return (
                f"{badge} *{signal.direction.value} {sym}* ({signal.timeframe})\n\n"
                f"*Entry:* {entry_str}\n"
                f"*Stop Loss:* {sl_str}\n"
                f"*Take Profit:*\n{tp_lines}\n"
                f"*Risk/Reward:* {rr_str} | *Score:* {signal.confluence_score}/100 ({signal.five_factor_score}/5)\n\n"
                f"*Setup:* {self._clean_md(setup_label)}\n"
                f"*Why:* {why_clean}\n\n"
                f"_Signal-only alert • No auto-trade placed_"
            )

        reasons_clean = ", ".join(self._clean_md(r) for r in signal.rejection_reasons[:3]) or self._clean_md(
            signal.status.value
        )
        return (
            f"⚠️ *SIGNAL BLOCKED — {sym}* ({signal.timeframe})\n\n"
            f"*Reason:* {reasons_clean}\n"
            f"*Score:* {signal.confluence_score}/100 ({signal.five_factor_score}/5)\n"
            f"*Time:* {self._fmt_utc_short(signal.chart_data_timestamp_utc)}"
        )

    def format_outcome_markdown(
        self,
        signal_data: dict[str, Any],
        outcome_status: str,
        hit_price: float,
        hit_level: str,
        closed_at: str,
    ) -> str:
        sym = str(signal_data.get("symbol", ""))
        direction = str(signal_data.get("direction") or signal_data.get("action") or "")
        entry_val = signal_data.get("entry_price")
        sl_val = signal_data.get("stop_loss")
        rr_val = signal_data.get("planned_rr")
        entry_str = self._fmt_price(sym, float(entry_val)) if entry_val is not None else "N/A"
        hit_str = self._fmt_price(sym, hit_price)
        time_str = self._fmt_utc_short(closed_at)

        if outcome_status in {SignalStatus.TP_HIT.value, SignalStatus.TARGET_1_HIT.value}:
            tps = signal_data.get("take_profit") or []
            target_price = tps[0] if tps else hit_price
            if hit_level.startswith("TP") and hit_level[2:].isdigit():
                idx = int(hit_level[2:]) - 1
                if 0 <= idx < len(tps):
                    target_price = tps[idx]
            rr_line = f"\n*Planned R:R:* 1:{rr_val}" if rr_val else ""
            return (
                f"🎯 *TP HIT — {sym} ({direction})*\n\n"
                f"*Target Reached:* {self._clean_md(hit_level)} @ {self._fmt_price(sym, float(target_price))}\n"
                f"*Entry:* {entry_str}\n"
                f"*Market Price:* {hit_str}{rr_line}\n"
                f"*Closed:* {time_str}"
            )

        sl_str = self._fmt_price(sym, float(sl_val)) if sl_val is not None else hit_str
        return (
            f"🛑 *SL HIT — {sym} ({direction})*\n\n"
            f"*Stop Loss:* {sl_str}\n"
            f"*Entry:* {entry_str}\n"
            f"*Market Price:* {hit_str}\n"
            f"*Closed:* {time_str}"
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

    async def dispatch_signal_outcome(
        self,
        signal_data: dict[str, Any],
        outcome_status: str,
        hit_price: float,
        hit_level: str,
        closed_at: str,
    ) -> dict[str, Any]:
        """Dispatch clean SL_HIT or TP_HIT alert for a previously ACTIVE signal."""
        symbol = str(signal_data.get("symbol", ""))
        body = self.format_outcome_markdown(signal_data, outcome_status, hit_price, hit_level, closed_at)
        return await self.send_message(outcome_status, symbol, body)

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
