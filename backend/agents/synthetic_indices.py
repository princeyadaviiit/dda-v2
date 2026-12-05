"""Synthetic Indices Pure Technical Analysis Agent (NO NEWS/SENTIMENT)."""
from __future__ import annotations

from typing import Any

from backend.indicators import (
    calculate_atr,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    detect_fair_value_gaps,
    detect_order_blocks,
    determine_structure,
    find_swings,
)
from backend.models import ChartFinding, Direction, NormalizedCandle, SetupType, utc_iso


class SyntheticIndicesAgent:
    """
    Pure technical analysis for Deriv synthetic indices.

    Key differences from real markets:
    1. NO NEWS/SENTIMENT - computer-generated ticks
    2. Predictable volatility patterns
    3. Pure price action obeys technical rules perfectly
    4. Quick mean reversion opportunities
    5. Clean structure breaks without manipulation
    """

    def __init__(self, pip_sizes: dict[str, float], volatility_specs: dict[str, int]):
        self.pip_sizes = pip_sizes
        self.volatility_specs = volatility_specs

    def analyze(
        self,
        symbol: str,
        candles_m15: list[NormalizedCandle],
        candles_m5: list[NormalizedCandle],
        candles_m1: list[NormalizedCandle],
    ) -> dict[str, Any]:
        """
        Analyze synthetic index with pure technical approach.

        Returns dict with:
        - setup_type: SNIPER (high prob, tight stop) or SCALP (quick in/out)
        - direction: BUY/SELL/WAIT
        - entry_zone, stop_loss, targets
        - strategy_name: specific pattern identified
        """
        m15 = [c for c in candles_m15 if c.is_closed] or candles_m15
        m5 = [c for c in candles_m5 if c.is_closed] or candles_m5
        m1 = [c for c in candles_m1 if c.is_closed] or candles_m1

        if len(m15) < 20 or len(m5) < 30 or len(m1) < 50:
            return {
                "symbol": symbol,
                "setup_type": "WAIT",
                "trade_category": None,
                "direction": None,
                "strategy_name": "INSUFFICIENT_DATA",
                "confidence": 0.0,
            }

        pip_size = self.pip_sizes.get(symbol, 0.01)
        base_volatility = self.volatility_specs.get(symbol, 75)

        # Calculate indicators across all timeframes
        m15_closes = [c.close for c in m15]
        m5_closes = [c.close for c in m5]
        m1_closes = [c.close for c in m1]

        m15_ema20 = calculate_ema(m15_closes, 20)
        m15_ema50 = calculate_ema(m15_closes, 50)
        m15_rsi = calculate_rsi(m15_closes, 14)
        m15_macd = calculate_macd(m15_closes, 12, 26, 9)
        m15_atr = calculate_atr(m15, 14)

        m5_ema9 = calculate_ema(m5_closes, 9)
        m5_ema21 = calculate_ema(m5_closes, 21)
        m5_rsi = calculate_rsi(m5_closes, 14)
        m5_atr = calculate_atr(m5, 14)

        m1_ema5 = calculate_ema(m1_closes, 5)
        m1_ema13 = calculate_ema(m1_closes, 13)
        m1_rsi = calculate_rsi(m1_closes, 14)
        m1_atr = calculate_atr(m1, 14)

        # Structure analysis
        m15_sh, m15_sl = find_swings(m15, left=3, right=3)
        m15_struct = determine_structure(m15, m15_sh, m15_sl)
        m5_sh, m5_sl = find_swings(m5, left=3, right=3)
        m5_struct = determine_structure(m5, m5_sh, m5_sl)

        last_price = m1[-1].close

        # Strategy 1: SNIPER - Clean structure break with multi-TF alignment
        sniper_setup = self._identify_sniper_trade(
            last_price, m15_struct, m5_struct,
            m15_ema20, m15_ema50, m15_rsi, m15_macd,
            m5_ema9, m5_ema21, m5_rsi,
            m1_ema5, m1_ema13, m1_rsi,
            m5_atr, base_volatility
        )

        if sniper_setup:
            return sniper_setup

        # Strategy 2: SCALP - Mean reversion on oversold/overbought
        scalp_setup = self._identify_scalp_trade(
            last_price, m5_rsi, m1_rsi, m1_ema5, m1_ema13,
            m1_atr, base_volatility
        )

        if scalp_setup:
            return scalp_setup

        # No clear setup
        return {
            "symbol": symbol,
            "setup_type": "WAIT",
            "trade_category": None,
            "direction": None,
            "strategy_name": "NO_CLEAR_SETUP",
            "confidence": 0.0,
        }

    def _identify_sniper_trade(
        self, price, m15_struct, m5_struct,
        m15_ema20, m15_ema50, m15_rsi, m15_macd,
        m5_ema9, m5_ema21, m5_rsi,
        m1_ema5, m1_ema13, m1_rsi,
        atr, volatility
    ) -> dict[str, Any] | None:
        """
        SNIPER TRADE: High probability, tight stop, hold for 20-50+ pips.

        Criteria:
        - M15 trend aligned (EMA20 > EMA50 for bullish)
        - M5 structure break in trend direction
        - M1 pullback complete (RSI reset)
        - MACD aligned
        """
        # Bullish sniper
        if (m15_ema20 > m15_ema50 and  # M15 uptrend
            m15_struct["trend"] == "BULLISH" and
            m5_struct["trend"] == "BULLISH" and
            str(m15_macd["state"]) in {"BULLISH", "BULLISH_CROSS"} and
            m5_ema9 > m5_ema21 and  # M5 aligned
            30 < m1_rsi < 50 and  # M1 pullback reset
            m1_ema5 > m1_ema13):  # M1 starting to turn up

            entry = round(price, 2)
            # Tight stop below recent swing or EMA
            stop = round(price - atr * 0.6, 2)  # 0.6 ATR stop (tight)
            risk = entry - stop

            # Targets based on volatility
            multiplier = 1.5 if volatility < 50 else 2.0 if volatility < 100 else 2.5
            tp1 = round(entry + risk * multiplier, 2)
            tp2 = round(entry + risk * (multiplier * 1.5), 2)
            tp3 = round(entry + risk * (multiplier * 2.5), 2)

            return {
                "symbol": "",
                "setup_type": "SNIPER",
                "trade_category": "SNIPER",
                "direction": "BUY",
                "strategy_name": "MULTI_TF_TREND_CONTINUATION",
                "entry": entry,
                "stop_loss": stop,
                "targets": [tp1, tp2, tp3],
                "risk_reward": round((tp2 - entry) / risk, 2),
                "confidence": 0.85,
                "rationale": f"M15 uptrend + M5 BOS + M1 pullback reset. {volatility}% vol index.",
            }

        # Bearish sniper
        if (m15_ema20 < m15_ema50 and  # M15 downtrend
            m15_struct["trend"] == "BEARISH" and
            m5_struct["trend"] == "BEARISH" and
            str(m15_macd["state"]) in {"BEARISH", "BEARISH_CROSS"} and
            m5_ema9 < m5_ema21 and  # M5 aligned
            50 < m1_rsi < 70 and  # M1 pullback reset
            m1_ema5 < m1_ema13):  # M1 starting to turn down

            entry = round(price, 2)
            stop = round(price + atr * 0.6, 2)
            risk = stop - entry

            multiplier = 1.5 if volatility < 50 else 2.0 if volatility < 100 else 2.5
            tp1 = round(entry - risk * multiplier, 2)
            tp2 = round(entry - risk * (multiplier * 1.5), 2)
            tp3 = round(entry - risk * (multiplier * 2.5), 2)

            return {
                "symbol": "",
                "setup_type": "SNIPER",
                "trade_category": "SNIPER",
                "direction": "SELL",
                "strategy_name": "MULTI_TF_TREND_CONTINUATION",
                "entry": entry,
                "stop_loss": stop,
                "targets": [tp1, tp2, tp3],
                "risk_reward": round((entry - tp2) / risk, 2),
                "confidence": 0.85,
                "rationale": f"M15 downtrend + M5 BOS + M1 pullback reset. {volatility}% vol index.",
            }

        return None

    def _identify_scalp_trade(
        self, price, m5_rsi, m1_rsi, m1_ema5, m1_ema13, atr, volatility
    ) -> dict[str, Any] | None:
        """
        SCALP TRADE: Quick mean reversion, 5-15 pip targets, ultra-tight stop.

        Criteria:
        - M5 RSI extreme (< 30 or > 70)
        - M1 RSI starting to reverse
        - M1 EMA crossover imminent
        """
        # Bullish scalp (oversold reversal)
        if m5_rsi < 30 and 25 < m1_rsi < 40 and m1_ema5 > m1_ema13:
            entry = round(price, 2)
            stop = round(price - atr * 0.3, 2)  # Ultra-tight 0.3 ATR
            risk = entry - stop

            # Quick scalp targets
            tp1 = round(entry + risk * 1.5, 2)  # 1.5R quick exit
            tp2 = round(entry + risk * 2.5, 2)  # 2.5R if it runs

            return {
                "symbol": "",
                "setup_type": "SCALP",
                "trade_category": "SCALP",
                "direction": "BUY",
                "strategy_name": "OVERSOLD_MEAN_REVERSION",
                "entry": entry,
                "stop_loss": stop,
                "targets": [tp1, tp2],
                "risk_reward": round((tp1 - entry) / risk, 2),
                "confidence": 0.75,
                "rationale": f"M5 RSI {m5_rsi:.1f} oversold + M1 reversal. Quick scalp.",
            }

        # Bearish scalp (overbought reversal)
        if m5_rsi > 70 and 60 < m1_rsi < 75 and m1_ema5 < m1_ema13:
            entry = round(price, 2)
            stop = round(price + atr * 0.3, 2)
            risk = stop - entry

            tp1 = round(entry - risk * 1.5, 2)
            tp2 = round(entry - risk * 2.5, 2)

            return {
                "symbol": "",
                "setup_type": "SCALP",
                "trade_category": "SCALP",
                "direction": "SELL",
                "strategy_name": "OVERBOUGHT_MEAN_REVERSION",
                "entry": entry,
                "stop_loss": stop,
                "targets": [tp1, tp2],
                "risk_reward": round((entry - tp1) / risk, 2),
                "confidence": 0.75,
                "rationale": f"M5 RSI {m5_rsi:.1f} overbought + M1 reversal. Quick scalp.",
            }

        return None
