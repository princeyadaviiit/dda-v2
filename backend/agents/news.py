"""BOT 02 — Macro News & Economic Calendar Context Agent."""
from __future__ import annotations

from typing import Any

from backend.adapters.news_adapter import NewsAdapter
from backend.models import NewsFinding, utc_iso


class NewsAgent:
    """Evaluates verifiable calendar events and blackout windows; never fabricates headlines."""

    def __init__(self, adapter: NewsAdapter, pre_minutes: int = 20, post_minutes: int = 15):
        self.adapter = adapter
        self.pre_minutes = pre_minutes
        self.post_minutes = post_minutes

    async def analyze(self, symbol: str) -> NewsFinding:
        raw_events, quality = await self.adapter.fetch_calendar()
        if quality == "UNKNOWN":
            return NewsFinding(
                symbol=symbol,
                as_of=utc_iso(),
                items=[],
                event_risk="UNKNOWN",
                blackout_active=False,
                minutes_to_event=None,
                directional_hypothesis="NEUTRAL",
                evidence_quality="UNKNOWN",
                unknowns=[
                    f"Economic calendar unavailable ({self.adapter._last_error or 'feed error'}); returning UNKNOWN."
                ],
            )

        filtered = self.adapter.filter_for_symbol(
            symbol,
            raw_events,
            pre_minutes=self.pre_minutes,
            post_minutes=self.post_minutes,
        )
        unknowns: list[str] = []
        if quality == "STALE":
            unknowns.append("Using cached calendar snapshot due to feed refresh error.")

        return NewsFinding(
            symbol=symbol,
            as_of=utc_iso(),
            items=filtered["items"],
            event_risk=filtered["event_risk"],
            blackout_active=bool(filtered["blackout_active"]),
            minutes_to_event=filtered["minutes_to_event"],
            directional_hypothesis="CAUTION_EVENT_RISK" if filtered["blackout_active"] else "NEUTRAL",
            evidence_quality="STALE" if quality == "STALE" else "VERIFIED",
            unknowns=unknowns,
        )
