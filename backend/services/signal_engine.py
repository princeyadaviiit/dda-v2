"""Signal Engine — 5-factor + 100-point ICT confluence scoring and strict validation."""
from __future__ import annotations

from typing import Any

from backend.models import (
    Action,
    ChartFinding,
    DataQuality,
    DecisionProposal,
    Direction,
    EntryZone,
    NewsFinding,
    QuoteSnapshot,
    RiskDecision,
    ScoutFinding,
    SentimentFinding,
    SetupType,
    Signal,
    SignalStatus,
    utc_iso,
)


class SignalEngine:
    """Combines six-agent outputs into verified BUY/SELL signals or explicit NO_TRADE/REJECTED audit records."""

    def __init__(self, allowed_symbols: list[str], signal_cfg: dict[str, Any]):
        self.allowed_symbols = set(allowed_symbols)
        self.signal_cfg = signal_cfg
        self.five_factor_min = int(signal_cfg.get("five_factor_model", {}).get("min_threshold", 3))
        self.weighted_min = int(signal_cfg.get("weighted_model", {}).get("min_threshold", 60))

    def _compute_five_factor(
        self,
        scout: ScoutFinding,
        news: NewsFinding,
        sentiment: SentimentFinding,
        charts: ChartFinding,
    ) -> tuple[int, list[str]]:
        score = 0
        notes: list[str] = []
        target_dir = charts.direction.value if charts.direction else None

        # 1. H4 directional bias supports setup
        if target_dir and (
            (target_dir == "BUY" and charts.htf_bias == "BULLISH")
            or (target_dir == "SELL" and charts.htf_bias == "BEARISH")
        ):
            score += 1
            notes.append(f"[1/1] H4 directional bias aligned ({charts.htf_bias})")
        else:
            notes.append(f"[0/1] H4 bias ({charts.htf_bias}) not aligned")

        # 2. H1 structure/level/FVG/OB supports setup
        active_fvgs = [f for f in charts.fvgs if not f.mitigated]
        active_obs = [o for o in charts.order_blocks if not o.mitigated]
        if charts.h1_structure != "NEUTRAL" or active_fvgs or active_obs:
            score += 1
            notes.append(f"[1/1] H1/ICT structure supported (FVG={len(active_fvgs)}, OB={len(active_obs)})")
        else:
            notes.append("[0/1] H1 structure & ICT zones absent")

        # 3. M15 trigger (BOS/CHoCH/liquidity sweep/setup candidate)
        if charts.setup_candidate and (charts.bos_events or charts.choch_events or charts.liquidity_sweeps):
            score += 1
            notes.append("[1/1] M15 BOS/CHoCH or liquidity sweep trigger confirmed")
        else:
            notes.append("[0/1] M15 trigger not confirmed")

        # 4. Momentum/MACD/ATR expansion
        macd_state = str(charts.indicators.get("macd_state", "NEUTRAL"))
        mom_ok = (
            (target_dir == "BUY" and macd_state in {"BULLISH", "BULLISH_CROSS"})
            or (target_dir == "SELL" and macd_state in {"BEARISH", "BEARISH_CROSS"})
            or scout.range_expansion >= 1.2
        )
        if mom_ok:
            score += 1
            notes.append(f"[1/1] Momentum/MACD supportive ({macd_state}, exp={scout.range_expansion:.2f}x)")
        else:
            notes.append(f"[0/1] Momentum/MACD weak ({macd_state})")

        # 5. News/sentiment clearance (optional unknown does not fail, only active blackout/conflict fails)
        if not news.blackout_active and (
            sentiment.label == "UNKNOWN"
            or (target_dir == "BUY" and sentiment.label != "BEARISH")
            or (target_dir == "SELL" and sentiment.label != "BULLISH")
        ):
            score += 1
            notes.append(f"[1/1] Macro news clear (blackout={news.blackout_active}, sentiment={sentiment.label})")
        else:
            notes.append("[0/1] Macro blackout or sentiment contradiction")

        return score, notes

    def _compute_weighted_score(
        self,
        scout: ScoutFinding,
        news: NewsFinding,
        sentiment: SentimentFinding,
        charts: ChartFinding,
    ) -> tuple[int, dict[str, int]]:
        target_dir = charts.direction.value if charts.direction else None
        breakdown = {
            "htf_structure_and_fvg": 0,
            "ltf_trigger_and_liquidity": 0,
            "momentum_macd_rsi_atr": 0,
            "order_block_and_ote_zone": 0,
            "macro_news_and_sentiment": 0,
        }

        if target_dir and (
            (target_dir == "BUY" and charts.htf_bias == "BULLISH")
            or (target_dir == "SELL" and charts.htf_bias == "BEARISH")
        ):
            breakdown["htf_structure_and_fvg"] += 18
        if any(not f.mitigated for f in charts.fvgs):
            breakdown["htf_structure_and_fvg"] += 12

        if charts.bos_events or charts.choch_events:
            breakdown["ltf_trigger_and_liquidity"] += 15
        if charts.liquidity_sweeps:
            breakdown["ltf_trigger_and_liquidity"] += 10

        macd_state = str(charts.indicators.get("macd_state", "NEUTRAL"))
        if target_dir == "BUY" and macd_state in {"BULLISH", "BULLISH_CROSS"}:
            breakdown["momentum_macd_rsi_atr"] += 12
        elif target_dir == "SELL" and macd_state in {"BEARISH", "BEARISH_CROSS"}:
            breakdown["momentum_macd_rsi_atr"] += 12
        if scout.range_expansion >= 1.15:
            breakdown["momentum_macd_rsi_atr"] += 8

        if any(not o.mitigated for o in charts.order_blocks):
            breakdown["order_block_and_ote_zone"] += 10
        if charts.ote_zone:
            breakdown["order_block_and_ote_zone"] += 5

        if not news.blackout_active:
            breakdown["macro_news_and_sentiment"] += 6
        if sentiment.label != "UNKNOWN":
            breakdown["macro_news_and_sentiment"] += 4

        return sum(breakdown.values()), breakdown

    def evaluate(
        self,
        correlation_id: str,
        symbol: str,
        quote: QuoteSnapshot | None,
        scout: ScoutFinding,
        news: NewsFinding,
        sentiment: SentimentFinding,
        charts: ChartFinding,
        decision: DecisionProposal,
        risk: RiskDecision,
    ) -> Signal:
        five_score, factor_notes = self._compute_five_factor(scout, news, sentiment, charts)
        confluence, weighted_breakdown = self._compute_weighted_score(scout, news, sentiment, charts)

        rejection_reasons: list[str] = []
        if symbol not in self.allowed_symbols:
            rejection_reasons.append("UNKNOWN_SYMBOL")
        if quote is None or quote.data_quality != DataQuality.OK:
            rejection_reasons.append(f"DATA_QUALITY_{quote.data_quality.value if quote else 'MISSING'}")
        if not risk.approved:
            rejection_reasons.extend(risk.reason_codes)

        action = decision.action
        direction: Direction | None = decision.direction
        status = SignalStatus.NO_TRADE

        if rejection_reasons and action in {Action.BUY, Action.SELL}:
            status = SignalStatus.REJECTED
            action = Action.SKIP
            direction = None
        elif action in {Action.BUY, Action.SELL}:
            if five_score < self.five_factor_min:
                rejection_reasons.append(f"FIVE_FACTOR_BELOW_MIN ({five_score}/{self.five_factor_min})")
            if confluence < self.weighted_min:
                rejection_reasons.append(f"CONFLUENCE_BELOW_MIN ({confluence}/{self.weighted_min})")
            if not charts.invalidation and not decision.invalidations:
                rejection_reasons.append("MISSING_INVALIDATION")
            if rejection_reasons:
                status = SignalStatus.REJECTED
                action = Action.WAIT
                direction = None
            else:
                status = SignalStatus.ACTIVE
        elif action == Action.SKIP:
            status = SignalStatus.REJECTED
            if not rejection_reasons:
                rejection_reasons.append("DECISION_SKIP")
        else:
            status = SignalStatus.NO_TRADE

        entry_zone: EntryZone | None = None
        if charts.entry_zone and "low" in charts.entry_zone and "high" in charts.entry_zone:
            entry_zone = EntryZone(low=charts.entry_zone["low"], high=charts.entry_zone["high"])

        entry_price = decision.entry or (
            round((entry_zone.low + entry_zone.high) / 2.0, 6) if entry_zone else (quote.last if quote else None)
        )
        stop_loss = decision.stop_loss if decision.stop_loss is not None else charts.stop_loss
        targets = decision.take_profit if decision.take_profit else charts.targets
        invalidation = "; ".join(decision.invalidations) if decision.invalidations else (
            charts.invalidation or "No trade setup active."
        )

        return Signal(
            correlation_id=correlation_id,
            symbol=symbol,
            action=action,
            direction=direction,
            setup_type=charts.setup_type if charts.setup_candidate else SetupType.NONE,
            timeframe="M15",
            entry_zone=entry_zone if action in {Action.BUY, Action.SELL} else None,
            entry_price=entry_price if action in {Action.BUY, Action.SELL} else None,
            stop_loss=stop_loss if action in {Action.BUY, Action.SELL} else None,
            take_profit=targets if action in {Action.BUY, Action.SELL} else [],
            invalidation_reason=invalidation,
            planned_rr=risk.planned_rr or charts.risk_reward,
            five_factor_score=five_score,
            factor_notes=factor_notes,
            confluence_score=confluence,
            weighted_breakdown=weighted_breakdown,
            reasoning=decision.thesis,
            chart_source=f"TradingView MCP ({quote.chart_symbol if quote else symbol})",
            chart_data_timestamp_utc=quote.provider_timestamp if quote else utc_iso(),
            data_age_seconds=quote.data_age_seconds if quote else 9999.0,
            status=status,
            execution_mode="SIGNAL_ONLY",
            rejection_reasons=list(dict.fromkeys(rejection_reasons)),
            agent_summary={
                "scout": {"score": scout.candidate_score, "session": scout.session, "atr_14": scout.atr_14},
                "news": {"event_risk": news.event_risk, "blackout": news.blackout_active, "quality": news.evidence_quality},
                "sentiment": {"label": sentiment.label, "coverage": sentiment.source_coverage},
                "charts": {
                    "h4": charts.h4_structure,
                    "h1": charts.h1_structure,
                    "m15": charts.m15_structure,
                    "bos": charts.bos_events[:2],
                    "choch": charts.choch_events[:2],
                    "sweeps": charts.liquidity_sweeps[:2],
                    "indicators": charts.indicators,
                },
                "risk": {"approved": risk.approved, "reasons": risk.reason_codes, "planned_rr": risk.planned_rr},
                "decision": {"action": decision.action.value, "model": decision.model_id, "confidence": decision.confidence},
            },
        )

    @staticmethod
    def check_sl_tp_hit(
        signal_data: dict[str, Any],
        current_price: float | None,
        post_candles: list[Any] | None = None,
    ) -> dict[str, Any] | None:
        """
        Evaluate whether an ACTIVE signal has hit Stop Loss or Take Profit.
        Checks live price and strictly post-signal candles; evaluates SL first defensively.
        """
        if str(signal_data.get("status", "")) != SignalStatus.ACTIVE.value:
            return None

        direction = str(signal_data.get("direction") or "")
        sl = signal_data.get("stop_loss")
        tps = [float(x) for x in (signal_data.get("take_profit") or []) if x is not None]
        if direction not in {"BUY", "SELL"} or sl is None or not tps:
            return None

        sl_val = float(sl)
        created_at = str(signal_data.get("created_at") or "")
        highs: list[float] = []
        lows: list[float] = []

        if current_price is not None and current_price > 0:
            highs.append(float(current_price))
            lows.append(float(current_price))

        for bar in post_candles or []:
            open_time = str(getattr(bar, "open_time", "") or (bar.get("open_time", "") if isinstance(bar, dict) else ""))
            if created_at and open_time and open_time < created_at:
                continue
            hi = getattr(bar, "high", None) if not isinstance(bar, dict) else bar.get("high")
            lo = getattr(bar, "low", None) if not isinstance(bar, dict) else bar.get("low")
            if hi is not None:
                highs.append(float(hi))
            if lo is not None:
                lows.append(float(lo))

        if not highs or not lows:
            return None

        max_high = max(highs)
        min_low = min(lows)

        if direction == "BUY":
            if min_low <= sl_val:
                return {
                    "new_status": SignalStatus.SL_HIT.value,
                    "hit_level": "SL",
                    "hit_price": min_low,
                    "reason": f"BUY stop loss {sl_val} hit (observed {min_low})",
                }
            for idx in range(len(tps) - 1, -1, -1):
                if max_high >= tps[idx]:
                    return {
                        "new_status": SignalStatus.TP_HIT.value,
                        "hit_level": f"TP{idx + 1}",
                        "hit_price": max_high,
                        "reason": f"BUY TP{idx + 1} ({tps[idx]}) hit (observed {max_high})",
                    }
        else:  # SELL
            if max_high >= sl_val:
                return {
                    "new_status": SignalStatus.SL_HIT.value,
                    "hit_level": "SL",
                    "hit_price": max_high,
                    "reason": f"SELL stop loss {sl_val} hit (observed {max_high})",
                }
            for idx in range(len(tps) - 1, -1, -1):
                if min_low <= tps[idx]:
                    return {
                        "new_status": SignalStatus.TP_HIT.value,
                        "hit_level": f"TP{idx + 1}",
                        "hit_price": min_low,
                        "reason": f"SELL TP{idx + 1} ({tps[idx]}) hit (observed {min_low})",
                    }
        return None
