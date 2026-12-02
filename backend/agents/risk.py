"""BOT 05 — Deterministic Risk Validation Policy Gate (Zero LLM)."""
from __future__ import annotations

from typing import Any

from backend.models import (
    ChartFinding,
    DataQuality,
    Direction,
    NewsFinding,
    QuoteSnapshot,
    RiskDecision,
    utc_iso,
)


class RiskAgent:
    """Pure deterministic policy evaluator. Cannot be overridden by AI or Decision agent."""

    def __init__(self, allowed_symbols: list[str], risk_cfg: dict[str, Any], max_age_seconds: int = 90):
        self.allowed_symbols = set(allowed_symbols)
        self.risk_cfg = risk_cfg
        self.max_age_seconds = max_age_seconds

    def evaluate(
        self,
        symbol: str,
        quote: QuoteSnapshot | None,
        chart: ChartFinding,
        news: NewsFinding,
        kill_switch_active: bool,
        proposed_direction: Direction | None = None,
        entry_price: float | None = None,
        stop_loss: float | None = None,
        targets: list[float] | None = None,
    ) -> RiskDecision:
        reasons: list[str] = []
        ruleset_version = str(self.risk_cfg.get("ruleset_version", "risk-v1.0"))
        min_rr = float(self.risk_cfg.get("minimum_risk_reward", 1.5))
        min_atr_mult = float(self.risk_cfg.get("min_stop_atr_multiple", 0.5))
        max_atr_mult = float(self.risk_cfg.get("max_stop_atr_multiple", 4.0))
        max_spread_map = self.risk_cfg.get("max_spread_pips", {})

        if symbol not in self.allowed_symbols:
            reasons.append("UNKNOWN_SYMBOL")

        if kill_switch_active or bool(self.risk_cfg.get("kill_switch", {}).get("enabled", False)):
            reasons.append("KILL_SWITCH_ACTIVE")

        if quote is None or quote.data_quality != DataQuality.OK:
            reasons.append(f"DATA_QUALITY_{quote.data_quality.value if quote else 'MISSING'}")
        elif quote.data_age_seconds > self.max_age_seconds:
            reasons.append("STALE_MARKET_DATA")

        spread_pips = quote.spread_pips if quote else None
        max_spread = float(max_spread_map.get(symbol, 999.0))
        if spread_pips is not None and spread_pips > max_spread:
            reasons.append(f"SPREAD_TOO_WIDE ({spread_pips} > {max_spread})")

        if news.blackout_active:
            reasons.append("NEWS_EVENT_BLACKOUT")

        direction = proposed_direction or chart.direction
        if direction is None:
            reasons.append("NO_EXPLICIT_DIRECTION")

        eff_entry = entry_price
        if eff_entry is None and chart.entry_zone:
            eff_entry = (chart.entry_zone["low"] + chart.entry_zone["high"]) / 2.0
        eff_stop = stop_loss if stop_loss is not None else chart.stop_loss
        eff_targets = targets if targets else chart.targets

        if eff_entry is None or eff_stop is None or not eff_targets:
            reasons.append("INCOMPLETE_TRADE_GEOMETRY")
            return RiskDecision(
                symbol=symbol,
                approved=False,
                mode="signal_only",
                reason_codes=reasons,
                spread_pips=spread_pips,
                checked_at=utc_iso(),
                ruleset_version=ruleset_version,
            )

        if direction == Direction.BUY and eff_stop >= eff_entry:
            reasons.append("INVALID_STOP_SIDE_BUY")
        elif direction == Direction.SELL and eff_stop <= eff_entry:
            reasons.append("INVALID_STOP_SIDE_SELL")

        stop_dist = abs(eff_entry - eff_stop)
        atr = float(chart.indicators.get("atr_14", 0.0) or 0.0)
        if atr > 0:
            ratio = stop_dist / atr
            if ratio < min_atr_mult:
                reasons.append(f"STOP_TOO_TIGHT ({ratio:.2f}x ATR < {min_atr_mult}x)")
            elif ratio > max_atr_mult:
                reasons.append(f"STOP_TOO_WIDE ({ratio:.2f}x ATR > {max_atr_mult}x)")

        primary_target = eff_targets[1] if len(eff_targets) >= 2 else eff_targets[0]
        if direction == Direction.BUY and primary_target <= eff_entry:
            reasons.append("INVALID_TARGET_SIDE_BUY")
        elif direction == Direction.SELL and primary_target >= eff_entry:
            reasons.append("INVALID_TARGET_SIDE_SELL")

        planned_rr = round(abs(primary_target - eff_entry) / stop_dist, 2) if stop_dist > 0 else 0.0
        if planned_rr < min_rr:
            reasons.append(f"RISK_REWARD_BELOW_MIN ({planned_rr:.2f} < {min_rr:.2f})")

        return RiskDecision(
            symbol=symbol,
            approved=len(reasons) == 0,
            mode="signal_only",
            reason_codes=reasons if reasons else ["APPROVED_SIGNAL_ONLY"],
            approved_size=0.0,  # Signal-only mode: zero broker position execution
            max_loss_estimate=0.0,
            planned_rr=planned_rr,
            spread_pips=spread_pips,
            checked_at=utc_iso(),
            ruleset_version=ruleset_version,
        )
