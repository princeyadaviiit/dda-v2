# DDA Agent Accuracy & AGY Engine Enhancement Plan

## Problems Identified
1. **Wide TP/SL ranges** - Fixed 1.5R, 2.5R, 3.0R multipliers don't respect market structure
2. **Deterministic geometry** - ChartsAgent calculates entries/stops/targets before AGY engine runs
3. **No learning mechanism** - System forgets mistakes after each session
4. **Missing volume profile** - Critical market structure data not analyzed
5. **Auto-start behavior** - No manual control over when system begins trading analysis
6. **AGY engine is secondary** - Only validates pre-calculated trades instead of doing primary analysis

## Solution Architecture

### Phase 1: Manual Start Control & Pair Selection
- Add `system_active` boolean flag to database
- Dashboard "START SYSTEM" button (green) that enables analysis
- Only run cycles when: `system_active=True AND selected_pairs.length > 0`
- Persistent across restarts until manually stopped

### Phase 2: Volume Profile Integration
- Fetch Volume Profile data from TradingView MCP (`data_get_study_values`)
- Extract: POC (Point of Control), VAH (Value Area High), VAL (Value Area Low)
- Add Volume Profile zones to evidence packet for AGY analysis
- Use VP levels as confluence for entries/stops/targets

### Phase 3: AGY Engine as Primary Decision Maker
**Current Flow:**
```
ChartsAgent calculates geometry → AGY validates → Risk approves
```

**New Flow:**
```
Bots collect raw data → AGY analyzes everything → AGY calculates geometry → Risk approves
```

**Changes:**
- ChartsAgent becomes pure data collector: structure, FVG, OB, sweeps, indicators
- Remove geometry calculation from ChartsAgent (entry_zone, stop_loss, targets)
- AGY engine receives: raw market structure + volume profile + all bot findings
- AGY engine outputs: complete trade plan with entry, stop, TP1, TP2, TP3, invalidation
- Enhanced prompt with volume profile context and market structure rules

### Phase 4: Persistent Learning System
**Trade History Database:**
```sql
CREATE TABLE trade_lessons (
  lesson_id TEXT PRIMARY KEY,
  symbol TEXT,
  setup_type TEXT,
  entry_conditions JSON,  -- What AGY saw when it made decision
  decision_rationale TEXT,  -- Why AGY chose this trade
  outcome TEXT,  -- SL_HIT, TP1_HIT, TP2_HIT, TP3_HIT
  outcome_price REAL,
  outcome_timestamp TEXT,
  lesson_learned TEXT,  -- What went wrong/right
  created_at TEXT
)
```

**Learning Mechanism:**
1. When SL/TP hits, extract what went wrong:
   - SL hit → AGY stop was too tight, or direction was wrong, or structure broke
   - Early TP hit → targets were too ambitious for volatility
2. Generate "lesson_learned" text using AGY itself in reflection mode
3. Store in database with full context
4. On next session, inject recent lessons (last 50) into AGY prompt:
   ```
   LESSONS FROM PAST TRADES:
   - EURUSD: Bearish M15 BOS without H4 confirmation → SL hit. Lesson: Require H4 alignment.
   - XAUUSD: Entry at premium zone during news → SL hit. Lesson: Avoid entries during event risk.
   ```

### Phase 5: Enhanced AGY Prompt with Market Structure Rules
**Add to AGY prompt:**
- Volume Profile POC/VAH/VAL levels as key reference points
- Entry rules: near discount (bullish) or premium (bearish), with VP confluence
- Stop rules: beyond structure + volume void, 0.5-2.0x ATR (dynamic based on structure)
- Target rules: next liquidity zone, VP POC, previous swing, Fibonacci extensions
- R:R minimum 1.5 but calculated from REAL levels, not fixed multipliers
- Invalidation: specific price/candle close that breaks setup thesis

### Phase 6: Realistic Entry/Stop/Target Calculation
**AGY Decision Schema (Enhanced):**
```json
{
  "action": "BUY|SELL|WAIT|SKIP",
  "direction": "BUY|SELL|null",
  "confidence": 0.0-1.0,
  "thesis": "string",
  
  "trade_geometry": {
    "entry_price": 1.08450,
    "entry_rationale": "Bullish H1 OB at discount + VP VAL confluence",
    "stop_loss": 1.08320,
    "stop_rationale": "Below H1 swing low + 0.8x ATR buffer",
    "targets": [
      {"level": 1.08650, "type": "TP1", "rationale": "M15 liquidity sweep high"},
      {"level": 1.08850, "type": "TP2", "rationale": "Volume Profile POC"},
      {"level": 1.09100, "type": "TP3", "rationale": "H4 swing high + premium zone"}
    ],
    "risk_reward": 2.1,
    "invalidation_price": 1.08280,
    "invalidation_rule": "M15 close below stop_loss"
  },
  
  "supporting_evidence_ids": [...],
  "contradicting_evidence_ids": [...],
  "volume_profile_analysis": "POC at 1.08750 acts as magnet...",
  "lessons_applied": ["lesson_id_123", "lesson_id_456"]
}
```

## Implementation Order
1. Manual start control (backend flag + dashboard button) - 1 hour
2. Volume profile data fetching - 2 hours
3. Refactor ChartsAgent to pure data collector - 1 hour
4. Enhanced AGY prompt with VP + market structure rules - 2 hours
5. Trade lessons database + storage - 2 hours
6. Learning reflection after SL/TP hit - 2 hours
7. Inject lessons into AGY prompt - 1 hour
8. Update decision schema for new geometry format - 2 hours
9. Testing & validation - 3 hours

**Total: ~16 hours**

## Expected Outcomes
- Tighter, more realistic stop losses based on actual structure
- Targets aligned with real liquidity zones and volume profile
- AGY engine makes all trading decisions with full market context
- System learns from mistakes and improves over time
- Manual control prevents unwanted trading analysis
- Better prop firm account pass rate through realistic trade sizing and structure-based entries
