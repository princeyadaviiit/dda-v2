"""BOT 03 — Sentiment Agent."""
from __future__ import annotations

from backend.adapters.sentiment_adapter import SentimentAdapter
from backend.models import SentimentFinding


class SentimentAgent:
    """Evaluates approved sentiment feeds with strict UNKNOWN fallback."""

    def __init__(self, adapter: SentimentAdapter):
        self.adapter = adapter

    async def analyze(self, symbol: str) -> SentimentFinding:
        return await self.adapter.fetch(symbol)
