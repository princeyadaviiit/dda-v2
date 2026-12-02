"""Sentiment adapter returning honest UNKNOWN unless an approved source is configured."""
from __future__ import annotations

from backend.config import Settings
from backend.models import SentimentFinding, utc_iso


class SentimentAdapter:
    """Aggregates permitted sentiment feeds; never fabricates scores when unconfigured."""

    def __init__(self, settings: Settings):
        self.settings = settings

    async def fetch(self, symbol: str) -> SentimentFinding:
        if not self.settings.sentiment_api_key:
            return SentimentFinding(
                symbol=symbol,
                as_of=utc_iso(),
                score=None,
                label="UNKNOWN",
                sample_count=0,
                source_coverage="NONE",
                hype_score=None,
                sources=[],
                limitations=[
                    "No approved sentiment API configured (SENTIMENT_API_KEY empty); returning UNKNOWN."
                ],
            )

        # Even if key exists, do not guess an undocumented vendor endpoint.
        return SentimentFinding(
            symbol=symbol,
            as_of=utc_iso(),
            score=None,
            label="UNKNOWN",
            sample_count=0,
            source_coverage="NONE",
            hype_score=None,
            sources=[],
            limitations=[
                "SENTIMENT_API_KEY set, but provider endpoint schema not bound; returning UNKNOWN safely."
            ],
        )
