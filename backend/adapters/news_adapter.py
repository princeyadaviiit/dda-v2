"""Macro news & economic calendar adapter with honest UNKNOWN fallback."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.models import NewsItem, utc_iso, utc_now

CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


class NewsAdapter:
    """Fetches verifiable economic calendar events with caching; never fabricates headlines."""

    def __init__(self, cache_ttl_seconds: int = 600):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cached_events: list[dict[str, Any]] = []
        self._cached_at: datetime | None = None
        self._last_error: str | None = None

    async def fetch_calendar(self) -> tuple[list[dict[str, Any]], str]:
        now = utc_now()
        if (
            self._cached_at is not None
            and (now - self._cached_at).total_seconds() < self.cache_ttl_seconds
            and self._cached_events
        ):
            return self._cached_events, "VERIFIED"

        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                resp = await client.get(CALENDAR_URL, headers={"User-Agent": "DDA-Agent/1.0"})
            if resp.status_code != 200:
                self._last_error = f"Calendar HTTP {resp.status_code}"
                return (self._cached_events, "STALE") if self._cached_events else ([], "UNKNOWN")
            data = resp.json()
            if not isinstance(data, list):
                self._last_error = "Unexpected calendar payload type"
                return ([], "UNKNOWN")
            self._cached_events = data
            self._cached_at = now
            self._last_error = None
            return data, "VERIFIED"
        except Exception as exc:
            self._last_error = str(exc)
            if self._cached_events:
                return self._cached_events, "STALE"
            return [], "UNKNOWN"

    def filter_for_symbol(
        self,
        symbol: str,
        raw_events: list[dict[str, Any]],
        pre_minutes: int = 20,
        post_minutes: int = 15,
    ) -> dict[str, Any]:
        currencies = {symbol[:3].upper(), symbol[3:6].upper()}
        if symbol == "XAUUSD":
            currencies = {"USD", "XAU"}

        now = utc_now()
        matched: list[NewsItem] = []
        blackout_active = False
        min_minutes: int | None = None
        highest_impact = "LOW"

        for ev in raw_events:
            ccy = str(ev.get("country", "")).upper()
            if ccy not in currencies:
                continue
            impact_raw = str(ev.get("impact", "Low")).upper()
            impact = "HIGH" if "HIGH" in impact_raw else ("MEDIUM" if "MED" in impact_raw else "LOW")
            date_str = str(ev.get("date", "")).strip()
            event_dt: datetime | None = None
            if date_str:
                try:
                    event_dt = datetime.fromisoformat(date_str).astimezone(timezone.utc)
                except ValueError:
                    event_dt = None

            if event_dt is not None:
                diff_min = int((event_dt - now).total_seconds() // 60)
                if -post_minutes <= diff_min <= pre_minutes and impact == "HIGH":
                    blackout_active = True
                if -120 <= diff_min <= 240:
                    if min_minutes is None or abs(diff_min) < abs(min_minutes):
                        min_minutes = diff_min
                    if impact == "HIGH":
                        highest_impact = "HIGH"
                    elif impact == "MEDIUM" and highest_impact != "HIGH":
                        highest_impact = "MEDIUM"
                    matched.append(
                        NewsItem(
                            headline=str(ev.get("title", "Economic Event")),
                            source="ForexFactory Calendar",
                            url="https://www.forexfactory.com/calendar",
                            published_at=utc_iso(event_dt),
                            retrieved_at=utc_iso(now),
                            event_time=utc_iso(event_dt),
                            currency=ccy,
                            impact=impact,  # type: ignore[arg-type]
                            actual=ev.get("actual") or None,
                            forecast=ev.get("forecast") or None,
                            previous=ev.get("previous") or None,
                            fact_summary=f"{ccy} {ev.get('title', '')} ({impact})".strip(),
                        )
                    )

        return {
            "items": matched[:10],
            "blackout_active": blackout_active,
            "minutes_to_event": min_minutes,
            "event_risk": highest_impact if matched else "LOW",
            "last_error": self._last_error,
        }
