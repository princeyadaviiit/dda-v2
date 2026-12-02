"""Deterministic technical indicators (ATR, EMA, RSI, MACD, momentum, volume)."""
from __future__ import annotations

from typing import Sequence

from backend.models import NormalizedCandle


def calculate_ema_series(values: Sequence[float], period: int) -> list[float]:
    """Return EMA series aligned with input values."""
    if not values or period <= 0:
        return []
    k = 2.0 / (period + 1)
    series: list[float] = [float(values[0])]
    for price in values[1:]:
        series.append(float(price) * k + series[-1] * (1.0 - k))
    return series


def calculate_ema(closes: Sequence[float], period: int) -> float:
    series = calculate_ema_series(closes, period)
    return series[-1] if series else 0.0


def calculate_rsi(closes: Sequence[float], period: int = 14) -> float:
    """Wilder-smoothed RSI on closing prices."""
    if len(closes) < period + 1:
        return 50.0
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas[:period]]
    losses = [max(-d, 0.0) for d in deltas[:period]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    for d in deltas[period:]:
        gain = max(d, 0.0)
        loss = max(-d, 0.0)
        avg_gain = ((avg_gain * (period - 1)) + gain) / period
        avg_loss = ((avg_loss * (period - 1)) + loss) / period

    if avg_loss == 0.0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 4)


def calculate_atr(candles: Sequence[NormalizedCandle], period: int = 14) -> float:
    """Wilder-smoothed Average True Range."""
    if len(candles) < 2:
        return 0.0
    trs: list[float] = []
    for i in range(1, len(candles)):
        cur = candles[i]
        prev_close = candles[i - 1].close
        tr = max(
            cur.high - cur.low,
            abs(cur.high - prev_close),
            abs(cur.low - prev_close),
        )
        trs.append(tr)

    if len(trs) < period:
        return round(sum(trs) / len(trs), 6)

    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = ((atr * (period - 1)) + tr) / period
    return round(atr, 6)


def calculate_macd(
    closes: Sequence[float],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> dict[str, float | str]:
    """Calculate MACD (12, 26, 9) line, signal line, histogram, and crossover state."""
    if len(closes) < slow_period + signal_period:
        return {
            "macd_line": 0.0,
            "signal_line": 0.0,
            "histogram": 0.0,
            "prev_histogram": 0.0,
            "state": "NEUTRAL",
        }
    ema_fast = calculate_ema_series(closes, fast_period)
    ema_slow = calculate_ema_series(closes, slow_period)
    macd_series = [f - s for f, s in zip(ema_fast, ema_slow)]
    signal_series = calculate_ema_series(macd_series, signal_period)
    hist_series = [m - sig for m, sig in zip(macd_series, signal_series)]

    macd_val = round(macd_series[-1], 6)
    sig_val = round(signal_series[-1], 6)
    hist_val = round(hist_series[-1], 6)
    prev_hist = round(hist_series[-2], 6) if len(hist_series) >= 2 else 0.0

    if prev_hist <= 0 < hist_val:
        state = "BULLISH_CROSS"
    elif prev_hist >= 0 > hist_val:
        state = "BEARISH_CROSS"
    elif hist_val > 0 and macd_val > sig_val:
        state = "BULLISH"
    elif hist_val < 0 and macd_val < sig_val:
        state = "BEARISH"
    else:
        state = "NEUTRAL"

    return {
        "macd_line": macd_val,
        "signal_line": sig_val,
        "histogram": hist_val,
        "prev_histogram": prev_hist,
        "state": state,
    }


def calculate_momentum(candles: Sequence[NormalizedCandle], lookback: int = 5) -> float:
    """Percentage price change over lookback bars."""
    if len(candles) <= lookback:
        return 0.0
    base = candles[-1 - lookback].close
    if base == 0:
        return 0.0
    return round(((candles[-1].close - base) / base) * 100.0, 4)


def calculate_range_expansion(candles: Sequence[NormalizedCandle], lookback: int = 20) -> float:
    """Ratio of most recent candle range to rolling average range."""
    if len(candles) < 3:
        return 1.0
    window = candles[-min(len(candles), lookback + 1):-1]
    avg_range = sum(max(c.high - c.low, 1e-9) for c in window) / max(len(window), 1)
    if avg_range <= 0:
        return 1.0
    cur_range = candles[-1].high - candles[-1].low
    return round(cur_range / avg_range, 3)


def calculate_volume_ratio(candles: Sequence[NormalizedCandle], lookback: int = 20) -> float | None:
    """Ratio of current tick_volume to rolling average tick_volume, or None if unavailable."""
    if len(candles) < 3:
        return None
    vols = [c.tick_volume for c in candles[-min(len(candles), lookback + 1):-1] if c.tick_volume > 0]
    if not vols or candles[-1].tick_volume <= 0:
        return None
    avg_vol = sum(vols) / len(vols)
    if avg_vol <= 0:
        return None
    return round(candles[-1].tick_volume / avg_vol, 3)
