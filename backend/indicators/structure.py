"""Deterministic ICT & SMC market structure analysis (BOS, CHoCH, OB, FVG, Liquidity, OTE)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.models import ICTZone, NormalizedCandle


@dataclass
class SwingPoint:
    index: int
    price: float
    timestamp: str
    kind: str  # "HIGH" or "LOW"


def find_swings(
    candles: Sequence[NormalizedCandle],
    left: int = 3,
    right: int = 3,
) -> tuple[list[SwingPoint], list[SwingPoint]]:
    """Detect confirmed swing highs and lows without look-ahead bias."""
    highs: list[SwingPoint] = []
    lows: list[SwingPoint] = []
    n = len(candles)
    if n < left + right + 1:
        return highs, lows

    for i in range(left, n - right):
        window = candles[i - left : i + right + 1]
        cur_high = candles[i].high
        cur_low = candles[i].low
        if cur_high == max(c.high for c in window):
            highs.append(SwingPoint(index=i, price=cur_high, timestamp=candles[i].close_time, kind="HIGH"))
        if cur_low == min(c.low for c in window):
            lows.append(SwingPoint(index=i, price=cur_low, timestamp=candles[i].close_time, kind="LOW"))
    return highs, lows


def determine_structure(
    candles: Sequence[NormalizedCandle],
    swing_highs: list[SwingPoint],
    swing_lows: list[SwingPoint],
) -> dict[str, object]:
    """Identify HH/HL vs LH/LL trend, Break of Structure (BOS), and Change of Character (CHoCH)."""
    if not candles:
        return {"trend": "NEUTRAL", "bos": [], "choch": [], "last_swing_high": None, "last_swing_low": None}

    last_close = candles[-1].close
    bos: list[str] = []
    choch: list[str] = []

    prior_highs = swing_highs[-3:]
    prior_lows = swing_lows[-3:]

    trend = "NEUTRAL"
    if len(prior_highs) >= 2 and len(prior_lows) >= 2:
        hh = prior_highs[-1].price > prior_highs[-2].price
        hl = prior_lows[-1].price > prior_lows[-2].price
        lh = prior_highs[-1].price < prior_highs[-2].price
        ll = prior_lows[-1].price < prior_lows[-2].price
        if hh and hl:
            trend = "BULLISH"
        elif lh and ll:
            trend = "BEARISH"
        elif hh or hl:
            trend = "BULLISH" if last_close > prior_highs[-2].price else "NEUTRAL"
        elif lh or ll:
            trend = "BEARISH" if last_close < prior_lows[-2].price else "NEUTRAL"

    last_sh = prior_highs[-1] if prior_highs else None
    last_sl = prior_lows[-1] if prior_lows else None

    if last_sh and last_close > last_sh.price:
        if trend == "BEARISH":
            choch.append(f"BULLISH_CHOCH above {last_sh.price}")
        else:
            bos.append(f"BULLISH_BOS above {last_sh.price}")
            trend = "BULLISH"
    if last_sl and last_close < last_sl.price:
        if trend == "BULLISH":
            choch.append(f"BEARISH_CHOCH below {last_sl.price}")
        else:
            bos.append(f"BEARISH_BOS below {last_sl.price}")
            trend = "BEARISH"

    # Also inspect recent candle closes against preceding swing
    if len(candles) >= 5 and last_sh:
        for c in candles[-4:-1]:
            if c.close > last_sh.price and not any("BULLISH_" in x for x in bos + choch):
                bos.append(f"RECENT_BULLISH_BOS above {last_sh.price}")
                break
    if len(candles) >= 5 and last_sl:
        for c in candles[-4:-1]:
            if c.close < last_sl.price and not any("BEARISH_" in x for x in bos + choch):
                bos.append(f"RECENT_BEARISH_BOS below {last_sl.price}")
                break

    return {
        "trend": trend,
        "bos": bos,
        "choch": choch,
        "last_swing_high": last_sh.price if last_sh else None,
        "last_swing_low": last_sl.price if last_sl else None,
    }


def detect_fair_value_gaps(
    candles: Sequence[NormalizedCandle],
    timeframe: str,
    atr: float,
    min_atr_ratio: float = 0.15,
) -> list[ICTZone]:
    """Detect 3-candle ICT Fair Value Gaps and track whether subsequent price mitigated them."""
    zones: list[ICTZone] = []
    if len(candles) < 3:
        return zones

    min_gap = max(atr * min_atr_ratio, 1e-6)
    for i in range(2, len(candles)):
        c1, _, c3 = candles[i - 2], candles[i - 1], candles[i]
        later = candles[i + 1 :]
        if c3.low > c1.high and (c3.low - c1.high) >= min_gap:
            mitigated = any(bar.low <= c1.high for bar in later)
            zones.append(
                ICTZone(
                    kind="FVG_BULL",
                    timeframe=timeframe,
                    low=round(c1.high, 6),
                    high=round(c3.low, 6),
                    midpoint=round((c1.high + c3.low) / 2.0, 6),
                    mitigated=mitigated,
                    timestamp=c3.close_time,
                )
            )
        elif c1.low > c3.high and (c1.low - c3.high) >= min_gap:
            mitigated = any(bar.high >= c1.low for bar in later)
            zones.append(
                ICTZone(
                    kind="FVG_BEAR",
                    timeframe=timeframe,
                    low=round(c3.high, 6),
                    high=round(c1.low, 6),
                    midpoint=round((c3.high + c1.low) / 2.0, 6),
                    mitigated=mitigated,
                    timestamp=c3.close_time,
                )
            )
    return zones[-8:]


def detect_order_blocks(
    candles: Sequence[NormalizedCandle],
    timeframe: str,
    atr: float,
    min_impulse_atr: float = 1.1,
) -> list[ICTZone]:
    """Detect last opposite candle before strong ATR displacement move."""
    zones: list[ICTZone] = []
    if len(candles) < 5 or atr <= 0:
        return zones

    for i in range(1, len(candles) - 2):
        ob_candle = candles[i]
        impulse_bars = candles[i + 1 : i + 3]
        later = candles[i + 3 :]

        # Bullish OB: bearish candle followed by strong upward displacement
        if ob_candle.close < ob_candle.open:
            move_up = max(b.high for b in impulse_bars) - ob_candle.low
            if move_up >= atr * min_impulse_atr and impulse_bars[-1].close > ob_candle.high:
                mitigated = any(b.close < ob_candle.low for b in later)
                zones.append(
                    ICTZone(
                        kind="OB_BULL",
                        timeframe=timeframe,
                        low=round(ob_candle.low, 6),
                        high=round(ob_candle.high, 6),
                        midpoint=round((ob_candle.low + ob_candle.high) / 2.0, 6),
                        mitigated=mitigated,
                        timestamp=ob_candle.close_time,
                    )
                )

        # Bearish OB: bullish candle followed by strong downward displacement
        if ob_candle.close > ob_candle.open:
            move_down = ob_candle.high - min(b.low for b in impulse_bars)
            if move_down >= atr * min_impulse_atr and impulse_bars[-1].close < ob_candle.low:
                mitigated = any(b.close > ob_candle.high for b in later)
                zones.append(
                    ICTZone(
                        kind="OB_BEAR",
                        timeframe=timeframe,
                        low=round(ob_candle.low, 6),
                        high=round(ob_candle.high, 6),
                        midpoint=round((ob_candle.low + ob_candle.high) / 2.0, 6),
                        mitigated=mitigated,
                        timestamp=ob_candle.close_time,
                    )
                )

    return zones[-6:]


def detect_liquidity_and_sweeps(
    candles: Sequence[NormalizedCandle],
    swing_highs: list[SwingPoint],
    swing_lows: list[SwingPoint],
    pip_size: float,
) -> tuple[list[dict[str, float | str]], list[str]]:
    """Identify buy-side/sell-side liquidity levels and recent sweep + reclaim events."""
    levels: list[dict[str, float | str]] = []
    sweeps: list[str] = []
    if len(candles) < 5:
        return levels, sweeps

    tol = max(pip_size * 8.0, 1e-6)
    for sh in swing_highs[-4:]:
        levels.append({"type": "BUY_SIDE_LIQUIDITY", "price": sh.price, "timestamp": sh.timestamp})
    for sl in swing_lows[-4:]:
        levels.append({"type": "SELL_SIDE_LIQUIDITY", "price": sl.price, "timestamp": sl.timestamp})

    # Equal highs / lows
    for i in range(len(swing_highs) - 1):
        if abs(swing_highs[i].price - swing_highs[i + 1].price) <= tol:
            levels.append({"type": "EQUAL_HIGHS", "price": swing_highs[i + 1].price, "timestamp": swing_highs[i + 1].timestamp})
    for i in range(len(swing_lows) - 1):
        if abs(swing_lows[i].price - swing_lows[i + 1].price) <= tol:
            levels.append({"type": "EQUAL_LOWS", "price": swing_lows[i + 1].price, "timestamp": swing_lows[i + 1].timestamp})

    recent = candles[-3:]
    for bar in recent:
        for sh in swing_highs[:-1][-3:]:
            if bar.high > sh.price and bar.close < sh.price:
                sweeps.append(f"BEARISH_LIQUIDITY_SWEEP above {sh.price}")
                break
        for sl in swing_lows[:-1][-3:]:
            if bar.low < sl.price and bar.close > sl.price:
                sweeps.append(f"BULLISH_LIQUIDITY_SWEEP below {sl.price}")
                break

    return levels[-10:], list(dict.fromkeys(sweeps))


def calculate_premium_discount_ote(
    candles: Sequence[NormalizedCandle],
    swing_highs: list[SwingPoint],
    swing_lows: list[SwingPoint],
) -> dict[str, float | str] | None:
    """Compute dealing range equilibrium (50%) and Fibonacci OTE (0.618-0.786)."""
    if not candles or not swing_highs or not swing_lows:
        return None
    range_high = max(s.price for s in swing_highs[-2:])
    range_low = min(s.price for s in swing_lows[-2:])
    if range_high <= range_low:
        return None

    span = range_high - range_low
    equilibrium = round(range_low + 0.5 * span, 6)
    last_close = candles[-1].close
    zone = "DISCOUNT" if last_close < equilibrium else "PREMIUM"

    bull_ote_high = round(range_high - 0.618 * span, 6)
    bull_ote_low = round(range_high - 0.786 * span, 6)
    bear_ote_low = round(range_low + 0.618 * span, 6)
    bear_ote_high = round(range_low + 0.786 * span, 6)

    return {
        "range_low": round(range_low, 6),
        "range_high": round(range_high, 6),
        "equilibrium": equilibrium,
        "current_zone": zone,
        "bull_ote_low": bull_ote_low,
        "bull_ote_high": bull_ote_high,
        "bear_ote_low": bear_ote_low,
        "bear_ote_high": bear_ote_high,
    }
