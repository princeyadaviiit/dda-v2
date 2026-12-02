"""BOT 04 — Multi-Timeframe ICT & Technical Chart Analysis Agent (4H + 1H + 15M)."""
from __future__ import annotations

from typing import Any

from backend.indicators import (
    calculate_atr,
    calculate_ema,
    calculate_macd,
    calculate_premium_discount_ote,
    calculate_rsi,
    detect_fair_value_gaps,
    detect_liquidity_and_sweeps,
    detect_order_blocks,
    determine_structure,
    find_swings,
)
from backend.models import ChartFinding, Direction, NormalizedCandle, SetupType, utc_iso


class ChartsAgent:
    """Deterministic H4/H1/M15 ICT structure + MACD/RSI/EMA/ATR trade geometry analyzer."""

    def __init__(self, pip_sizes: dict[str, float], signal_cfg: dict[str, Any]):
        self.pip_sizes = pip_sizes
        self.ind_cfg = signal_cfg.get("indicators", {})

    def analyze(
        self,
        symbol: str,
        candles_h4: list[NormalizedCandle],
        candles_h1: list[NormalizedCandle],
        candles_m15: list[NormalizedCandle],
        tv_studies: list[dict[str, Any]] | None = None,
    ) -> ChartFinding:
        h4 = [c for c in candles_h4 if c.is_closed] or candles_h4
        h1 = [c for c in candles_h1 if c.is_closed] or candles_h1
        m15 = [c for c in candles_m15 if c.is_closed] or candles_m15

        limitations: list[str] = []
        if len(h4) < 15 or len(h1) < 20 or len(m15) < 35:
            limitations.append(
                f"Insufficient closed bars (H4={len(h4)}, H1={len(h1)}, M15={len(m15)}) for full ICT structure."
            )
            return ChartFinding(
                symbol=symbol,
                as_of=utc_iso(),
                structure="DATA_INCOMPLETE",
                htf_bias="NEUTRAL",
                limitations=limitations,
                tv_study_values=tv_studies or [],
            )

        pip_size = self.pip_sizes.get(symbol, 0.0001)
        left = int(self.ind_cfg.get("pivot_left", 3))
        right = int(self.ind_cfg.get("pivot_right", 3))
        atr_period = int(self.ind_cfg.get("atr_period", 14))
        fvg_min_ratio = float(self.ind_cfg.get("fvg_min_atr_ratio", 0.15))

        # 1. H4 macro context
        h4_sh, h4_sl = find_swings(h4, left=left, right=right)
        h4_struct = determine_structure(h4, h4_sh, h4_sl)
        h4_closes = [c.close for c in h4]
        h4_ema20 = calculate_ema(h4_closes, 20)
        h4_ema50 = calculate_ema(h4_closes, 50)
        h4_bias = str(h4_struct["trend"])
        if h4_bias == "NEUTRAL":
            if h4_closes[-1] > h4_ema20 > h4_ema50:
                h4_bias = "BULLISH"
            elif h4_closes[-1] < h4_ema20 < h4_ema50:
                h4_bias = "BEARISH"

        # 2. H1 market structure + FVG + OB + OTE
        h1_sh, h1_sl = find_swings(h1, left=left, right=right)
        h1_struct = determine_structure(h1, h1_sh, h1_sl)
        h1_atr = calculate_atr(h1, atr_period)
        h1_fvgs = detect_fair_value_gaps(h1, "H1", h1_atr, fvg_min_ratio)
        h1_obs = detect_order_blocks(h1, "H1", h1_atr)
        ote_zone = calculate_premium_discount_ote(h1, h1_sh, h1_sl)

        # 3. M15 execution trigger, liquidity sweeps, FVGs, OBs, MACD, RSI, EMA
        m15_sh, m15_sl = find_swings(m15, left=left, right=right)
        m15_struct = determine_structure(m15, m15_sh, m15_sl)
        m15_atr = calculate_atr(m15, atr_period)
        m15_closes = [c.close for c in m15]
        m15_ema20 = calculate_ema(m15_closes, int(self.ind_cfg.get("ema_fast", 20)))
        m15_ema50 = calculate_ema(m15_closes, int(self.ind_cfg.get("ema_slow", 50)))
        m15_ema200 = calculate_ema(m15_closes, int(self.ind_cfg.get("ema_trend", 200)))
        m15_rsi = calculate_rsi(m15_closes, int(self.ind_cfg.get("rsi_period", 14)))
        m15_macd = calculate_macd(
            m15_closes,
            int(self.ind_cfg.get("macd_fast", 12)),
            int(self.ind_cfg.get("macd_slow", 26)),
            int(self.ind_cfg.get("macd_signal", 9)),
        )
        m15_fvgs = detect_fair_value_gaps(m15, "M15", m15_atr, fvg_min_ratio)
        m15_obs = detect_order_blocks(m15, "M15", m15_atr)
        liq_levels, sweeps = detect_liquidity_and_sweeps(m15, m15_sh, m15_sl, pip_size)

        all_fvgs = h1_fvgs + m15_fvgs
        all_obs = h1_obs + m15_obs
        bos_events = list(h4_struct["bos"]) + list(h1_struct["bos"]) + list(m15_struct["bos"])  # type: ignore[arg-type]
        choch_events = list(h4_struct["choch"]) + list(h1_struct["choch"]) + list(m15_struct["choch"])  # type: ignore[arg-type]

        last_price = m15[-1].close
        indicators_summary = {
            "last_closed_price": round(last_price, 6),
            "atr_14": m15_atr,
            "h1_atr_14": h1_atr,
            "rsi_14": m15_rsi,
            "ema_20": round(m15_ema20, 6),
            "ema_50": round(m15_ema50, 6),
            "ema_200": round(m15_ema200, 6),
            "macd_line": m15_macd["macd_line"],
            "macd_signal": m15_macd["signal_line"],
            "macd_hist": m15_macd["histogram"],
            "macd_state": m15_macd["state"],
        }

        # Evaluate directional confluence without forcing trades
        bull_points = 0
        bear_points = 0
        conditions: list[str] = []

        if h4_bias == "BULLISH":
            bull_points += 2
            conditions.append("H4 structure/EMA bias is BULLISH")
        elif h4_bias == "BEARISH":
            bear_points += 2
            conditions.append("H4 structure/EMA bias is BEARISH")

        if h1_struct["trend"] == "BULLISH":
            bull_points += 1
            conditions.append("H1 structure is BULLISH")
        elif h1_struct["trend"] == "BEARISH":
            bear_points += 1
            conditions.append("H1 structure is BEARISH")

        if m15_struct["trend"] == "BULLISH" or any("BULLISH" in e for e in m15_struct["bos"] + m15_struct["choch"]):  # type: ignore[operator]
            bull_points += 1
            conditions.append("M15 BOS/CHoCH or structure supports BULLISH")
        if m15_struct["trend"] == "BEARISH" or any("BEARISH" in e for e in m15_struct["bos"] + m15_struct["choch"]):  # type: ignore[operator]
            bear_points += 1
            conditions.append("M15 BOS/CHoCH or structure supports BEARISH")

        if any("BULLISH" in s for s in sweeps):
            bull_points += 1
            conditions.append("Recent M15 bullish sell-side liquidity sweep")
        if any("BEARISH" in s for s in sweeps):
            bear_points += 1
            conditions.append("Recent M15 bearish buy-side liquidity sweep")

        active_bull_fvgs = [f for f in all_fvgs if f.kind == "FVG_BULL" and not f.mitigated]
        active_bear_fvgs = [f for f in all_fvgs if f.kind == "FVG_BEAR" and not f.mitigated]
        active_bull_obs = [o for o in all_obs if o.kind == "OB_BULL" and not o.mitigated]
        active_bear_obs = [o for o in all_obs if o.kind == "OB_BEAR" and not o.mitigated]

        if active_bull_fvgs or active_bull_obs:
            bull_points += 1
        if active_bear_fvgs or active_bear_obs:
            bear_points += 1

        macd_state = str(m15_macd["state"])
        if macd_state in {"BULLISH", "BULLISH_CROSS"} and m15_rsi < 72:
            bull_points += 1
            conditions.append(f"M15 momentum supportive ({macd_state}, RSI={m15_rsi:.1f})")
        elif macd_state in {"BEARISH", "BEARISH_CROSS"} and m15_rsi > 28:
            bear_points += 1
            conditions.append(f"M15 momentum supportive ({macd_state}, RSI={m15_rsi:.1f})")

        direction: Direction | None = None
        setup_candidate = False
        setup_type = SetupType.NONE
        entry_zone: dict[str, float] | None = None
        stop_loss: float | None = None
        targets: list[float] = []
        invalidation = ""
        risk_reward: float | None = None

        if bull_points >= 4 and bull_points >= bear_points + 2 and m15_atr > 0:
            direction = Direction.BUY
        elif bear_points >= 4 and bear_points >= bull_points + 2 and m15_atr > 0:
            direction = Direction.SELL
        else:
            limitations.append(
                f"No decisive directional alignment (bull={bull_points}, bear={bear_points}); NO TRADE bias."
            )

        if direction == Direction.BUY:
            setup_candidate = True
            setup_type = (
                SetupType.ICT_SWEEP_OB_FVG
                if (any("BULLISH" in s for s in sweeps) and (active_bull_obs or active_bull_fvgs))
                else SetupType.TREND_PULLBACK
            )
            anchor_low = min(c.low for c in m15[-8:])
            if active_bull_obs:
                ob = active_bull_obs[-1]
                anchor_low = min(anchor_low, ob.low)
                entry_low = round(max(ob.low, last_price - m15_atr * 0.5), 6)
                entry_high = round(max(entry_low, last_price), 6)
            else:
                entry_low = round(last_price - m15_atr * 0.35, 6)
                entry_high = round(last_price, 6)
            entry_mid = (entry_low + entry_high) / 2.0
            stop_loss = round(anchor_low - m15_atr * 0.4, 6)
            risk_dist = entry_mid - stop_loss
            if risk_dist <= 0:
                stop_loss = round(entry_mid - m15_atr * 1.2, 6)
                risk_dist = entry_mid - stop_loss
            targets = [
                round(entry_mid + risk_dist * 1.5, 6),
                round(entry_mid + risk_dist * 2.5, 6),
                round(entry_mid + risk_dist * 3.0, 6),
            ]
            entry_zone = {"low": entry_low, "high": entry_high}
            risk_reward = round((targets[1] - entry_mid) / risk_dist, 2) if risk_dist > 0 else None
            invalidation = f"M15 close below bullish invalidation/OB low {stop_loss}"

        elif direction == Direction.SELL:
            setup_candidate = True
            setup_type = (
                SetupType.ICT_SWEEP_OB_FVG
                if (any("BEARISH" in s for s in sweeps) and (active_bear_obs or active_bear_fvgs))
                else SetupType.TREND_PULLBACK
            )
            anchor_high = max(c.high for c in m15[-8:])
            if active_bear_obs:
                ob = active_bear_obs[-1]
                anchor_high = max(anchor_high, ob.high)
                entry_high = round(min(ob.high, last_price + m15_atr * 0.5), 6)
                entry_low = round(min(entry_high, last_price), 6)
            else:
                entry_low = round(last_price, 6)
                entry_high = round(last_price + m15_atr * 0.35, 6)
            entry_mid = (entry_low + entry_high) / 2.0
            stop_loss = round(anchor_high + m15_atr * 0.4, 6)
            risk_dist = stop_loss - entry_mid
            if risk_dist <= 0:
                stop_loss = round(entry_mid + m15_atr * 1.2, 6)
                risk_dist = stop_loss - entry_mid
            targets = [
                round(entry_mid - risk_dist * 1.5, 6),
                round(entry_mid - risk_dist * 2.5, 6),
                round(entry_mid - risk_dist * 3.0, 6),
            ]
            entry_zone = {"low": entry_low, "high": entry_high}
            risk_reward = round((entry_mid - targets[1]) / risk_dist, 2) if risk_dist > 0 else None
            invalidation = f"M15 close above bearish invalidation/OB high {stop_loss}"

        return ChartFinding(
            symbol=symbol,
            as_of=utc_iso(),
            timeframes=["H4", "H1", "M15"],
            structure=str(h1_struct["trend"]),
            htf_bias=h4_bias if h4_bias in {"BULLISH", "BEARISH", "NEUTRAL"} else "NEUTRAL",  # type: ignore[arg-type]
            h4_structure=str(h4_struct["trend"]),
            h1_structure=str(h1_struct["trend"]),
            m15_structure=str(m15_struct["trend"]),
            bos_events=bos_events,
            choch_events=choch_events,
            fvgs=all_fvgs,
            order_blocks=all_obs,
            liquidity_sweeps=sweeps,
            levels=liq_levels,
            ote_zone={k: float(v) for k, v in ote_zone.items() if isinstance(v, (int, float))} if ote_zone else None,
            indicators=indicators_summary,
            tv_study_values=tv_studies or [],
            setup_candidate=setup_candidate,
            setup_type=setup_type,
            direction=direction,
            entry_zone=entry_zone,
            stop_loss=stop_loss,
            targets=targets,
            invalidation=invalidation,
            risk_reward=risk_reward,
            conditions=conditions,
            limitations=limitations,
        )
