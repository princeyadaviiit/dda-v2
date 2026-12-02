"""BOT 01 — Deterministic Market Scout Agent."""
from __future__ import annotations

from datetime import datetime, timezone

from backend.indicators import (
    calculate_atr,
    calculate_momentum,
    calculate_range_expansion,
    calculate_volume_ratio,
)
from backend.models import DataQuality, NormalizedCandle, QuoteSnapshot, ScoutFinding, utc_iso, utc_now


def classify_utc_session(dt: datetime) -> str:
    hour = dt.astimezone(timezone.utc).hour
    if 12 <= hour < 16:
        return "LONDON_NY_OVERLAP"
    if 7 <= hour < 12:
        return "LONDON"
    if 16 <= hour < 21:
        return "NEW_YORK"
    if 0 <= hour < 7:
        return "ASIA"
    return "OFF_PEAK"


class ScoutAgent:
    """Deterministic volatility, momentum, and session screener."""

    def __init__(self, allowed_symbols: list[str], atr_period: int = 14):
        self.allowed_symbols = set(allowed_symbols)
        self.atr_period = atr_period

    def analyze(
        self,
        symbol: str,
        m15_candles: list[NormalizedCandle],
        quote: QuoteSnapshot | None,
        data_quality: DataQuality,
    ) -> ScoutFinding:
        now_dt = utc_now()
        if symbol not in self.allowed_symbols:
            return ScoutFinding(
                symbol=symbol,
                as_of=utc_iso(now_dt),
                candidate_score=0.0,
                is_candidate=False,
                data_quality=DataQuality.UNKNOWN_SYMBOL,
                reasons=["Symbol rejected by allowlist."],
                missing_fields=["allowed_symbol"],
            )

        if data_quality != DataQuality.OK or len(m15_candles) < 20:
            missing = []
            if len(m15_candles) < 20:
                missing.append("m15_history_lt_20")
            if quote is None:
                missing.append("quote")
            return ScoutFinding(
                symbol=symbol,
                as_of=utc_iso(now_dt),
                candidate_score=0.0,
                is_candidate=False,
                session=classify_utc_session(now_dt),
                data_quality=data_quality if data_quality != DataQuality.OK else DataQuality.MISSING,
                reasons=[f"Scout aborted due to data quality: {data_quality.value}"],
                missing_fields=missing,
            )

        closed_bars = [c for c in m15_candles if c.is_closed] or m15_candles
        atr_14 = calculate_atr(closed_bars, self.atr_period)
        range_exp = calculate_range_expansion(closed_bars, 20)
        momentum_5 = calculate_momentum(closed_bars, 5)
        vol_ratio = calculate_volume_ratio(closed_bars, 20)
        session = classify_utc_session(now_dt)

        score = 20.0  # base score for valid fresh data
        reasons: list[str] = []
        missing_fields: list[str] = []

        if range_exp >= 1.30:
            score += 25.0
            reasons.append(f"Range expansion {range_exp:.2f}x >= 1.30x")
        elif range_exp >= 1.05:
            score += 12.0
            reasons.append(f"Moderate range expansion {range_exp:.2f}x")

        abs_mom = abs(momentum_5)
        if abs_mom >= 0.15:
            score += 25.0
            reasons.append(f"5-bar momentum {momentum_5:+.3f}%")
        elif abs_mom >= 0.05:
            score += 12.0
            reasons.append(f"Mild 5-bar momentum {momentum_5:+.3f}%")

        if vol_ratio is None:
            missing_fields.append("tick_volume")
        elif vol_ratio >= 1.25:
            score += 15.0
            reasons.append(f"Tick volume spike {vol_ratio:.2f}x")
        elif vol_ratio >= 1.0:
            score += 8.0

        if session in {"LONDON", "LONDON_NY_OVERLAP", "NEW_YORK"}:
            score += 15.0
            reasons.append(f"Active liquidity session: {session}")
        else:
            reasons.append(f"Low-liquidity session: {session}")

        if quote and quote.spread_pips is None:
            missing_fields.append("bid_ask_spread")

        candidate_score = round(min(score, 100.0), 2)
        is_candidate = candidate_score >= 45.0

        return ScoutFinding(
            symbol=symbol,
            as_of=utc_iso(now_dt),
            candidate_score=candidate_score,
            is_candidate=is_candidate,
            movement_metrics={
                "atr_14": atr_14,
                "range_expansion": range_exp,
                "momentum_5bar_pct": momentum_5,
                "volume_ratio": vol_ratio if vol_ratio is not None else -1.0,
            },
            atr_14=atr_14,
            range_expansion=range_exp,
            momentum_5bar=momentum_5,
            session=session,
            data_quality=DataQuality.OK,
            reasons=reasons,
            missing_fields=missing_fields,
        )
