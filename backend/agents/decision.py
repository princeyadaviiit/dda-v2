"""BOT 06 — Evidence Packet Synthesis & Antigravity Decision Agent."""
from __future__ import annotations

from typing import TYPE_CHECKING

from backend.models import (
    Action,
    ChartFinding,
    DecisionProposal,
    EvidencePacket,
    NewsFinding,
    QuoteSnapshot,
    ScoutFinding,
    SentimentFinding,
    utc_iso,
)

if TYPE_CHECKING:
    from backend.services.ai_reasoning_worker import AIReasoningWorker


class DecisionAgent:
    """Synthesizes sanitized evidence and requests bounded Antigravity CLI reasoning."""

    def __init__(self, ai_worker: AIReasoningWorker, allowed_symbols: list[str], min_rr: float = 1.5):
        self.ai_worker = ai_worker
        self.allowed_symbols = set(allowed_symbols)
        self.min_rr = min_rr

    def build_evidence_packet(
        self,
        symbol: str,
        quote: QuoteSnapshot,
        scout: ScoutFinding,
        news: NewsFinding,
        sentiment: SentimentFinding,
        charts: ChartFinding,
    ) -> EvidencePacket:
        disagreements: list[str] = []
        missing_fields = list(scout.missing_fields)

        if charts.h4_structure != charts.m15_structure and "NEUTRAL" not in {charts.h4_structure, charts.m15_structure}:
            disagreements.append(f"H4 ({charts.h4_structure}) disagrees with M15 ({charts.m15_structure})")
        if news.evidence_quality == "UNKNOWN":
            missing_fields.append("news_calendar")
        if sentiment.label == "UNKNOWN":
            missing_fields.append("sentiment")
        if charts.limitations:
            disagreements.extend(charts.limitations)

        return EvidencePacket(
            symbol=symbol,
            as_of=utc_iso(),
            data_quality=quote.data_quality.value,
            quote={
                "last": quote.last,
                "bid": quote.bid,
                "ask": quote.ask,
                "spread_pips": quote.spread_pips,
                "provider_timestamp": quote.provider_timestamp,
                "data_age_seconds": quote.data_age_seconds,
            },
            scout={
                "candidate_score": scout.candidate_score,
                "is_candidate": scout.is_candidate,
                "session": scout.session,
                "atr_14": scout.atr_14,
                "range_expansion": scout.range_expansion,
                "momentum_5bar": scout.momentum_5bar,
                "reasons": scout.reasons,
            },
            news={
                "event_risk": news.event_risk,
                "blackout_active": news.blackout_active,
                "minutes_to_event": news.minutes_to_event,
                "evidence_quality": news.evidence_quality,
                "headlines": [
                    {"headline": it.headline[:140], "impact": it.impact, "event_time": it.event_time}
                    for it in news.items[:5]
                ],
            },
            sentiment={
                "label": sentiment.label,
                "score": sentiment.score,
                "source_coverage": sentiment.source_coverage,
            },
            charts={
                "htf_bias": charts.htf_bias,
                "h4_structure": charts.h4_structure,
                "h1_structure": charts.h1_structure,
                "m15_structure": charts.m15_structure,
                "bos_events": charts.bos_events[:4],
                "choch_events": charts.choch_events[:4],
                "liquidity_sweeps": charts.liquidity_sweeps[:4],
                "fvg_count": len([f for f in charts.fvgs if not f.mitigated]),
                "ob_count": len([o for o in charts.order_blocks if not o.mitigated]),
                "indicators": charts.indicators,
                "ote_zone": charts.ote_zone,
                "setup_candidate": charts.setup_candidate,
                "setup_type": charts.setup_type.value,
                "direction": charts.direction.value if charts.direction else None,
                "entry_zone": charts.entry_zone,
                "stop_loss": charts.stop_loss,
                "targets": charts.targets,
                "invalidation": charts.invalidation,
                "risk_reward": charts.risk_reward,
            },
            disagreements=disagreements,
            missing_fields=list(dict.fromkeys(missing_fields)),
            risk_constraints={"mode": "SIGNAL_ONLY", "minimum_rr": self.min_rr},
        )

    async def decide(
        self,
        correlation_id: str,
        symbol: str,
        quote: QuoteSnapshot,
        scout: ScoutFinding,
        news: NewsFinding,
        sentiment: SentimentFinding,
        charts: ChartFinding,
        invoke_ai: bool = True,
    ) -> DecisionProposal:
        if symbol not in self.allowed_symbols:
            return DecisionProposal(symbol=symbol, action=Action.SKIP, thesis="Symbol outside allowlist.")

        packet = self.build_evidence_packet(symbol, quote, scout, news, sentiment, charts)

        if not charts.setup_candidate or charts.direction is None:
            return DecisionProposal(
                symbol=symbol,
                as_of=packet.as_of,
                action=Action.WAIT,
                direction=None,
                confidence=0.25,
                thesis="; ".join(charts.limitations) if charts.limitations else "No aligned H4/H1/M15 ICT setup.",
                missing_information=packet.missing_fields,
                model_id="deterministic-prefilter",
            )

        if invoke_ai:
            proposal = await self.ai_worker.reason_on_packet(correlation_id, packet)
            # Deterministic guard: AI cannot change symbol or invent missing geometry
            if proposal.action in {Action.BUY, Action.SELL}:
                if proposal.direction != charts.direction:
                    return DecisionProposal(
                        symbol=symbol,
                        as_of=packet.as_of,
                        action=Action.WAIT,
                        direction=None,
                        confidence=0.0,
                        thesis="Antigravity AI direction conflicted with deterministic chart setup; failing closed to WAIT.",
                        contradicting_evidence_ids=["direction_conflict"],
                        missing_information=packet.missing_fields,
                        model_id=proposal.model_id,
                    )
                if proposal.entry is None and charts.entry_zone:
                    proposal.entry = round((charts.entry_zone["low"] + charts.entry_zone["high"]) / 2.0, 6)
                if proposal.stop_loss is None:
                    proposal.stop_loss = charts.stop_loss
                if not proposal.take_profit:
                    proposal.take_profit = charts.targets
                if not proposal.invalidations and charts.invalidation:
                    proposal.invalidations = [charts.invalidation]
            return proposal

        entry_mid = (
            round((charts.entry_zone["low"] + charts.entry_zone["high"]) / 2.0, 6)
            if charts.entry_zone
            else quote.last
        )
        return DecisionProposal(
            symbol=symbol,
            as_of=packet.as_of,
            action=Action(charts.direction.value),
            direction=charts.direction,
            entry=entry_mid,
            stop_loss=charts.stop_loss,
            take_profit=charts.targets,
            confidence=0.6,
            thesis="Deterministic ICT alignment (AI reasoning deferred by budget/cooldown).",
            supporting_evidence_ids=charts.conditions[:4],
            invalidations=[charts.invalidation] if charts.invalidation else [],
            missing_information=packet.missing_fields,
            model_id="deterministic-fallback",
        )
