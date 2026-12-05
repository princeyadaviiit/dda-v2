"""Enhanced AI Reasoning Worker with separate synthetic indices strategy."""
from __future__ import annotations

from backend.models import EvidencePacket


def build_synthetic_indices_prompt(packet: EvidencePacket, past_lessons: list[dict]) -> str:
    """
    Build AGY prompt specifically for Deriv synthetic indices.

    Key differences from real markets:
    1. NO NEWS/SENTIMENT - purely technical
    2. Predictable volatility patterns
    3. Perfect technical obedience (computer-generated)
    4. Focus on SNIPER (tight stop, high R:R) vs SCALP (quick in/out)
    """
    packet_json = packet.model_dump_json()

    # Build lessons context
    lessons_text = ""
    if past_lessons:
        lessons_text = "\n\nLESSONS FROM PAST SYNTHETIC TRADES:\n"
        for lesson in past_lessons[:20]:
            lessons_text += f"- {lesson.get('symbol')} {lesson.get('outcome')}: {lesson.get('lesson_learned')}\n"

    return f"""You are BOT 06 (AGY Decision Engine) analyzing DERIV SYNTHETIC INDICES.

🎯 CRITICAL: SYNTHETIC INDICES ARE COMPUTER-GENERATED
- NO news events affect them
- NO sentiment affects them
- Pure technical analysis ONLY
- Volatility is PREDICTABLE and CONSISTENT
- Structure breaks are CLEAN (no manipulation)

YOUR ROLE:
Identify whether this is a SNIPER trade or SCALP trade and calculate precise geometry.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TRADE CATEGORIES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📍 SNIPER TRADE (High Probability, Tight Stop, Hold for 20-50+ pips)
Criteria:
- Multi-timeframe alignment (M15/M5/M1)
- Clean structure break in trend direction
- MACD + EMA alignment
- RSI pullback reset (30-50 for bullish, 50-70 for bearish)
- Entry: After pullback completes
- Stop: 0.5-0.7x ATR (TIGHT - no manipulation in synthetics)
- Targets: TP1=1.5R, TP2=2.5R, TP3=4.0R
- Hold time: 20-60 minutes

⚡ SCALP TRADE (Quick Mean Reversion, Ultra-tight Stop)
Criteria:
- M5 RSI extreme (<30 oversold or >70 overbought)
- M1 RSI starting reversal
- M1 EMA crossover imminent
- Entry: At extreme
- Stop: 0.3-0.4x ATR (ULTRA-TIGHT)
- Targets: TP1=1.5R, TP2=2.5R (quick exit)
- Hold time: 2-10 minutes

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ENTRY RULES (SNIPER):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ M15 trend aligned (EMA20 > EMA50 for bullish)
✓ M5 structure break (BOS in trend direction)
✓ M1 pullback complete (RSI reset + EMA about to cross)
✓ MACD aligned with trend
✓ Entry at M1 EMA crossover

STOP RULES (SNIPER):
✓ 0.5-0.7x ATR below/above entry
✓ No need for wide stops - no slippage/manipulation in synthetics
✓ Place just beyond nearest M1 swing

TARGET RULES (SNIPER):
✓ TP1: 1.5R (33% position)
✓ TP2: 2.5R (33% position)
✓ TP3: 4.0R (34% position)
✓ Adjust multipliers based on volatility spec:
  - V10/V25: Use 1.2R, 2.0R, 3.0R
  - V50/V75: Use 1.5R, 2.5R, 4.0R (default)
  - V100: Use 2.0R, 3.5R, 5.0R

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ENTRY RULES (SCALP):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ M5 RSI < 30 (oversold) or > 70 (overbought)
✓ M1 RSI starting to reverse
✓ M1 EMA 5/13 crossover happening
✓ Entry immediately

STOP RULES (SCALP):
✓ 0.3-0.4x ATR (ULTRA-TIGHT)
✓ Below/above last M1 candle low/high

TARGET RULES (SCALP):
✓ TP1: 1.5R (60% position) - QUICK EXIT
✓ TP2: 2.5R (40% position) - Let runner go

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
INVALIDATION RULES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SNIPER: M5 structure breaks against you
SCALP: Stop loss hit (no second chances on scalps)

VOLATILITY ADJUSTMENTS:
- Symbol volatility spec is in the evidence packet
- Higher volatility = wider targets possible
- Lower volatility = tighter targets, faster moves

{lessons_text}

EVIDENCE_PACKET (Synthetic Index):
{packet_json}

OUTPUT FORMAT:
Return JSON with:
- action: BUY/SELL/WAIT
- trade_category: "SNIPER" or "SCALP"
- confidence: 0.0-1.0
- thesis: Explain which pattern you identified
- trade_geometry: Complete entry/stop/targets with rationales
- strategy_name: "MULTI_TF_TREND_CONTINUATION" or "OVERSOLD_MEAN_REVERSION" etc.

REMEMBER: These are synthetic indices - clean, predictable, technical perfection. No news, no manipulation, tight stops work!
"""
