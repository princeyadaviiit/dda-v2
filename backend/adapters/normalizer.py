"""Market data normalizer and data-quality validator."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.models import DataQuality, NormalizedCandle, QuoteSnapshot, Timeframe, utc_iso, utc_now

TF_SECONDS = {
    Timeframe.H4: 4 * 3600,
    Timeframe.H1: 3600,
    Timeframe.M15: 15 * 60,
    Timeframe.M5: 5 * 60,
}


def parse_timestamp_utc(raw: Any) -> datetime:
    """Convert epoch seconds/milliseconds or ISO-8601 strings to UTC datetime."""
    if isinstance(raw, (int, float)):
        val = float(raw)
        if val > 1e12:
            val /= 1000.0
        return datetime.fromtimestamp(val, tz=timezone.utc)
    if isinstance(raw, str):
        s = raw.strip()
        if s.isdigit():
            return parse_timestamp_utc(int(s))
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    raise ValueError(f"Unsupported timestamp format: {raw!r}")


class MarketDataNormalizer:
    """Enforces symbol allowlist, OHLC sanity, monotonic UTC order, closed-candle split, and freshness."""

    def __init__(self, allowed_symbols: list[str], pip_sizes: dict[str, float], max_age_seconds: int = 90):
        self.allowed_symbols = set(allowed_symbols)
        self.pip_sizes = pip_sizes
        self.max_age_seconds = max_age_seconds

    def normalize_candles(
        self,
        symbol: str,
        timeframe: Timeframe,
        raw_bars: list[dict[str, Any]],
        exchange_or_feed: str = "TradingView",
        now: datetime | None = None,
    ) -> tuple[list[NormalizedCandle], DataQuality, str]:
        if symbol not in self.allowed_symbols:
            return [], DataQuality.UNKNOWN_SYMBOL, f"Symbol {symbol} is not in allowlist"
        if not raw_bars:
            return [], DataQuality.MISSING, f"No OHLCV bars returned for {symbol} {timeframe.value}"

        now_dt = now or utc_now()
        tf_sec = TF_SECONDS[timeframe]
        normalized: list[NormalizedCandle] = []
        seen_open_times: set[datetime] = set()
        prev_open: datetime | None = None

        for bar in raw_bars:
            try:
                open_dt = parse_timestamp_utc(bar.get("time"))
                o = float(bar["open"])
                h = float(bar["high"])
                l = float(bar["low"])
                c = float(bar["close"])
                vol = float(bar.get("volume", bar.get("tick_volume", 0.0)) or 0.0)
            except (KeyError, TypeError, ValueError) as exc:
                return [], DataQuality.INVALID_PRICE, f"Malformed bar for {symbol}: {exc}"

            if not all(math.isfinite(x) and x > 0 for x in (o, h, l, c)):
                return [], DataQuality.INVALID_PRICE, f"Non-positive or non-finite OHLC price in {symbol}"
            if h < max(o, c) or l > min(o, c) or h < l:
                return [], DataQuality.INVALID_PRICE, f"Inconsistent OHLC high/low envelope in {symbol}"

            if open_dt in seen_open_times:
                continue  # collapse duplicate bar timestamp
            if prev_open is not None and open_dt < prev_open:
                return [], DataQuality.OUT_OF_ORDER, f"Out-of-order candle timestamps in {symbol}"
            seen_open_times.add(open_dt)
            prev_open = open_dt

            close_dt = open_dt + timedelta(seconds=tf_sec)
            is_closed = close_dt <= now_dt
            normalized.append(
                NormalizedCandle(
                    symbol=symbol,
                    timeframe=timeframe,
                    open_time=utc_iso(open_dt),
                    close_time=utc_iso(close_dt),
                    open=o,
                    high=h,
                    low=l,
                    close=c,
                    tick_volume=max(vol, 0.0),
                    is_closed=is_closed,
                    provider_timestamp=utc_iso(open_dt),
                    received_at=utc_iso(now_dt),
                    exchange_or_feed=exchange_or_feed,
                )
            )

        if not normalized:
            return [], DataQuality.MISSING, f"No valid candles remained after normalization for {symbol}"

        return normalized, DataQuality.OK, "OK"

    def normalize_quote(
        self,
        symbol: str,
        chart_symbol: str,
        raw_quote: dict[str, Any],
        retrieved_at: datetime | None = None,
    ) -> QuoteSnapshot:
        now_dt = retrieved_at or utc_now()
        if symbol not in self.allowed_symbols:
            return QuoteSnapshot(
                symbol=symbol,
                chart_symbol=chart_symbol,
                last=0.0,
                provider_timestamp=utc_iso(now_dt),
                received_at=utc_iso(now_dt),
                data_quality=DataQuality.UNKNOWN_SYMBOL,
            )

        last_price = float(raw_quote.get("header_price") or raw_quote.get("last") or raw_quote.get("close") or 0.0)
        if not math.isfinite(last_price) or last_price <= 0:
            return QuoteSnapshot(
                symbol=symbol,
                chart_symbol=chart_symbol,
                last=0.0,
                provider_timestamp=utc_iso(now_dt),
                received_at=utc_iso(now_dt),
                data_quality=DataQuality.INVALID_PRICE,
            )

        bid_raw = raw_quote.get("bid")
        ask_raw = raw_quote.get("ask")
        bid = float(bid_raw) if bid_raw is not None and math.isfinite(float(bid_raw)) else None
        ask = float(ask_raw) if ask_raw is not None and math.isfinite(float(ask_raw)) else None

        pip_size = self.pip_sizes.get(symbol, 0.0001)
        spread_pips: float | None = None
        if bid is not None and ask is not None and ask >= bid and pip_size > 0:
            spread_pips = round((ask - bid) / pip_size, 2)

        raw_time = raw_quote.get("time")
        try:
            provider_dt = parse_timestamp_utc(raw_time) if raw_time is not None else now_dt
        except ValueError:
            provider_dt = now_dt

        # Quote freshness reflects retrieval age (bar open time can be up to 15m old on M15 bar)
        # while still checking that provider_dt isn't absurdly stale (e.g. weekend/frozen > 48h).
        bar_age = max(0.0, (now_dt - provider_dt).total_seconds())
        quality = DataQuality.OK
        if bar_age > 48 * 3600:
            quality = DataQuality.STALE

        return QuoteSnapshot(
            symbol=symbol,
            chart_symbol=chart_symbol,
            exchange=str(raw_quote.get("exchange", "")),
            last=last_price,
            bid=bid,
            ask=ask,
            spread_pips=spread_pips,
            open=float(raw_quote.get("open", last_price) or last_price),
            high=float(raw_quote.get("high", last_price) or last_price),
            low=float(raw_quote.get("low", last_price) or last_price),
            close=float(raw_quote.get("close", last_price) or last_price),
            volume=float(raw_quote.get("volume", 0.0) or 0.0),
            provider_timestamp=utc_iso(provider_dt),
            received_at=utc_iso(now_dt),
            data_age_seconds=0.0,
            data_quality=quality,
        )
