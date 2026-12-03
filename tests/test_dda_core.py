"""Comprehensive unit, integration, security, and fault-injection tests for DDA Agent."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from backend.adapters import MarketDataNormalizer
from backend.agents import ChartsAgent, DecisionAgent, NewsAgent, RiskAgent, ScoutAgent, SentimentAgent
from backend.config import Settings
from backend.core import Orchestrator
from backend.database import Database, Repository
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
from backend.main import create_app
from backend.models import (
    Action,
    DataQuality,
    Direction,
    NewsFinding,
    NormalizedCandle,
    QuoteSnapshot,
    ScoutFinding,
    SentimentFinding,
    SignalStatus,
    Timeframe,
    utc_iso,
)
from backend.services import ExecutionGateway, SignalEngine


def _make_candles(
    symbol: str = "EURUSD",
    tf: Timeframe = Timeframe.M15,
    count: int = 80,
    base_price: float = 1.0800,
    step: float = 0.0004,
) -> list[NormalizedCandle]:
    start = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    sec = {Timeframe.H4: 14400, Timeframe.H1: 3600, Timeframe.M15: 900}[tf]
    out: list[NormalizedCandle] = []
    price = base_price
    for i in range(count):
        # Create realistic wave with upward bias so swings, FVGs, and OBs form
        wave = (step * 1.4) if (i % 7 not in {4, 5}) else (-step * 0.9)
        o = price
        c = price + wave
        h = max(o, c) + abs(step) * 0.6
        l = min(o, c) - abs(step) * 0.5
        if i == count - 12:
            # Inject displacement candle for FVG & OB
            o = price
            c = price + step * 5.0
            h = c + step * 0.3
            l = o - step * 0.1
        open_dt = start + timedelta(seconds=i * sec)
        close_dt = open_dt + timedelta(seconds=sec)
        out.append(
            NormalizedCandle(
                symbol=symbol,
                timeframe=tf,
                open_time=utc_iso(open_dt),
                close_time=utc_iso(close_dt),
                open=round(o, 5),
                high=round(h, 5),
                low=round(l, 5),
                close=round(c, 5),
                tick_volume=1000.0 + (i % 5) * 200.0,
                is_closed=True,
                provider_timestamp=utc_iso(open_dt),
                received_at=utc_iso(close_dt),
            )
        )
        price = c
    return out


def test_execution_gateway_hard_deny() -> None:
    gw = ExecutionGateway()
    assert gw.EXECUTION_ENABLED is False
    assert gw.MODE == "SIGNAL_ONLY"
    with pytest.raises(RuntimeError, match="HARD DENY"):
        gw.submit_order(symbol="EURUSD", side="BUY", qty=1.0)
    with pytest.raises(RuntimeError, match="HARD DENY"):
        gw.modify_account(leverage=10)


def test_secret_redaction_and_safe_config() -> None:
    s = Settings(
        telegram_bot_token="123456:SECRET_TELEGRAM_TOKEN",
        news_api_key="SECRET_NEWS_KEY_999",
    )
    masked = s.redact_secrets("Failed sending with 123456:SECRET_TELEGRAM_TOKEN and SECRET_NEWS_KEY_999")
    assert "SECRET_TELEGRAM_TOKEN" not in masked
    assert "SECRET_NEWS_KEY_999" not in masked
    assert "[REDACTED]" in masked
    pub = s.safe_public_config()
    assert "SECRET_TELEGRAM_TOKEN" not in str(pub)
    assert "SECRET_NEWS_KEY_999" not in str(pub)


def test_indicators_macd_atr_rsi_and_ict_structure() -> None:
    candles = _make_candles(count=80, step=0.0005)
    closes = [c.close for c in candles]
    atr = calculate_atr(candles, 14)
    rsi = calculate_rsi(closes, 14)
    ema20 = calculate_ema(closes, 20)
    macd = calculate_macd(closes)

    assert atr > 0
    assert 0 <= rsi <= 100
    assert ema20 > 0
    assert "macd_line" in macd and "signal_line" in macd and "histogram" in macd
    assert macd["state"] in {"BULLISH", "BULLISH_CROSS", "BEARISH", "BEARISH_CROSS", "NEUTRAL"}

    sh, sl = find_swings(candles, left=2, right=2)
    struct = determine_structure(candles, sh, sl)
    fvgs = detect_fair_value_gaps(candles, "M15", atr, min_atr_ratio=0.05)
    obs = detect_order_blocks(candles, "M15", atr, min_impulse_atr=0.8)

    assert struct["trend"] in {"BULLISH", "BEARISH", "NEUTRAL"}
    assert len(fvgs) >= 1 or len(obs) >= 1


def test_normalizer_rejects_unknown_invalid_and_out_of_order() -> None:
    norm = MarketDataNormalizer(["EURUSD", "XAUUSD"], {"EURUSD": 0.0001, "XAUUSD": 0.1}, max_age_seconds=90)

    bars, dq, _ = norm.normalize_candles("BTCUSD", Timeframe.M15, [{"time": 1700000000, "open": 1, "high": 2, "low": 0.5, "close": 1.5}])
    assert dq == DataQuality.UNKNOWN_SYMBOL
    assert bars == []

    bars2, dq2, _ = norm.normalize_candles(
        "EURUSD",
        Timeframe.M15,
        [
            {"time": 1700000900, "open": 1.1, "high": 1.11, "low": 1.09, "close": 1.105},
            {"time": 1700000000, "open": 1.1, "high": 1.11, "low": 1.09, "close": 1.105},
        ],
    )
    assert dq2 == DataQuality.OUT_OF_ORDER

    bars3, dq3, _ = norm.normalize_candles(
        "EURUSD",
        Timeframe.M15,
        [{"time": 1700000000, "open": 1.1, "high": 1.05, "low": 1.09, "close": 1.1}],
    )
    assert dq3 == DataQuality.INVALID_PRICE


@pytest.mark.asyncio
async def test_antigravity_thinking_engine_probe() -> None:
    from backend.services import AIReasoningWorker

    db = Database(":memory:")
    repo = Repository(db)

    # Configured host binary
    s_real = Settings()
    worker_real = AIReasoningWorker(s_real, repo)
    st_real = await worker_real.probe()
    assert st_real.cli_available is True
    assert st_real.operational is True
    assert st_real.status == "OPERATIONAL"
    assert st_real.cli_version != ""

    # Missing binary fails closed without simulation
    s_missing = Settings(agy_executable=r"C:\nonexistent\agy_missing.exe")
    worker_missing = AIReasoningWorker(s_missing, repo)
    worker_missing.resolve_executable = lambda: None  # type: ignore[method-assign]
    st_missing = await worker_missing.probe()
    assert st_missing.cli_available is False
    assert st_missing.operational is False
    assert st_missing.status == "UNAVAILABLE"
    db.close()


def test_scout_news_sentiment_and_risk_agents() -> None:
    import asyncio
    s = Settings()
    candles = _make_candles("XAUUSD", Timeframe.M15, count=80, base_price=3600.0, step=2.5)
    quote = QuoteSnapshot(
        symbol="XAUUSD",
        chart_symbol="OANDA:XAUUSD",
        last=candles[-1].close,
        bid=candles[-1].close - 0.1,
        ask=candles[-1].close + 0.1,
        spread_pips=2.0,
        provider_timestamp=candles[-1].open_time,
    )

    scout = ScoutAgent(s.allowed_symbols)
    sf = scout.analyze("XAUUSD", candles, quote, DataQuality.OK)
    assert sf.data_quality == DataQuality.OK
    assert sf.atr_14 > 0

    charts_agent = ChartsAgent(s.pip_sizes, s.signal_cfg)
    h4 = _make_candles("XAUUSD", Timeframe.H4, count=40, base_price=3500.0, step=4.0)
    h1 = _make_candles("XAUUSD", Timeframe.H1, count=60, base_price=3550.0, step=3.0)
    cf = charts_agent.analyze("XAUUSD", h4, h1, candles)
    assert "macd_line" in cf.indicators

    # Risk gate must reject kill switch, wide spread, blackout, and bad stop side
    risk_agent = RiskAgent(s.allowed_symbols, s.risk_cfg)
    news_blackout = NewsFinding(symbol="XAUUSD", blackout_active=True, event_risk="HIGH", evidence_quality="VERIFIED")
    rd_veto = risk_agent.evaluate(
        "XAUUSD",
        quote,
        cf,
        news_blackout,
        kill_switch_active=True,
        proposed_direction=Direction.BUY,
        entry_price=3650.0,
        stop_loss=3660.0,  # invalid stop above entry for BUY
        targets=[3670.0, 3680.0],
    )
    assert rd_veto.approved is False
    assert "KILL_SWITCH_ACTIVE" in rd_veto.reason_codes
    assert "NEWS_EVENT_BLACKOUT" in rd_veto.reason_codes
    assert "INVALID_STOP_SIDE_BUY" in rd_veto.reason_codes

    # Sentiment fallback to UNKNOWN when unconfigured
    sent_agent = SentimentAgent(adapter=__import__("backend.adapters", fromlist=["SentimentAdapter"]).SentimentAdapter(s))
    sent = asyncio.run(sent_agent.analyze("XAUUSD"))
    assert sent.label == "UNKNOWN"


def test_signal_engine_and_api_endpoints() -> None:
    s = Settings(db_path=":memory:")
    app = create_app(settings=s, start_loops=False)
    mem_repo = app.state.orchestrator.repo
    mem_db = app.state.db

    client = TestClient(app)
    res_cfg = client.get("/api/config")
    assert res_cfg.status_code == 200
    assert res_cfg.json()["execution_mode"] == "SIGNAL_ONLY"
    assert res_cfg.json()["live_trading_enabled"] is False

    res_ks = client.post("/api/kill-switch", json={"enabled": True})
    assert res_ks.status_code == 200
    assert res_ks.json()["kill_switch_active"] is True
    assert mem_repo.get_kill_switch() is True

    # Test SignalEngine fail-closed when Risk vetoes
    se = SignalEngine(s.allowed_symbols, s.signal_cfg)
    quote = QuoteSnapshot(symbol="EURUSD", chart_symbol="FX:EURUSD", last=1.0850, provider_timestamp=utc_iso())
    scout = ScoutFinding(symbol="EURUSD", candidate_score=70.0, is_candidate=True, range_expansion=1.4)
    news = NewsFinding(symbol="EURUSD", event_risk="LOW", blackout_active=False, evidence_quality="VERIFIED")
    sent = SentimentFinding(symbol="EURUSD", label="UNKNOWN")
    charts = ChartsAgent(s.pip_sizes, s.signal_cfg).analyze(
        "EURUSD",
        _make_candles("EURUSD", Timeframe.H4, 30),
        _make_candles("EURUSD", Timeframe.H1, 40),
        _make_candles("EURUSD", Timeframe.M15, 60),
    )
    risk_veto = RiskAgent(s.allowed_symbols, s.risk_cfg).evaluate(
        "EURUSD", quote, charts, news, kill_switch_active=True
    )
    from backend.models import DecisionProposal
    dec = DecisionProposal(symbol="EURUSD", action=Action.BUY, direction=Direction.BUY, thesis="Test buy")
    sig = se.evaluate("cid-1", "EURUSD", quote, scout, news, sent, charts, dec, risk_veto)
    assert sig.status == SignalStatus.REJECTED
    assert sig.action == Action.SKIP
    assert "KILL_SWITCH_ACTIVE" in sig.rejection_reasons
    mem_db.close()


@pytest.mark.asyncio
async def test_orchestrator_handles_disconnected_mcp_gracefully() -> None:
    s = Settings()
    db = Database(":memory:")
    repo = Repository(db)
    orch = Orchestrator(s, repo)

    # Inject mock disconnected MCP probes
    from backend.models import MCPServerStatus
    orch.tv_client.probe = AsyncMock(  # type: ignore[method-assign]
        return_value=MCPServerStatus(name="tradingview", configured=True, connected=False, status="DISCONNECTED", last_error="CDP offline")
    )
    orch.cd_client.probe = AsyncMock(  # type: ignore[method-assign]
        return_value=MCPServerStatus(name="chrome-devtools", configured=True, connected=False, status="DISCONNECTED", last_error="CDP offline")
    )
    orch.tv_client.check_cdp = AsyncMock(return_value=(False, [], "CDP offline"))  # type: ignore[method-assign]

    res = await orch.run_full_cycle(trigger_source="TEST", force=True)
    assert res["status"] == "WAITING_FOR_MCP"
    assert orch.tracker.state.running is False
    db.close()


@pytest.mark.asyncio
async def test_decision_fail_closed_and_telegram_unconfigured() -> None:
    from backend.services import AIReasoningWorker, TelegramService

    s = Settings(telegram_bot_token="", telegram_chat_id="")
    db = Database(":memory:")
    repo = Repository(db)
    worker = AIReasoningWorker(s, repo)
    worker._invoke_agy_subprocess = lambda _prompt: "NOT_VALID_JSON"  # type: ignore[method-assign]

    dec_agent = DecisionAgent(worker, s.allowed_symbols)
    candles_h4 = _make_candles("EURUSD", Timeframe.H4, 30)
    candles_h1 = _make_candles("EURUSD", Timeframe.H1, 40)
    candles_m15 = _make_candles("EURUSD", Timeframe.M15, 60)
    quote = QuoteSnapshot(symbol="EURUSD", chart_symbol="FX:EURUSD", last=candles_m15[-1].close, provider_timestamp=utc_iso())
    scout = ScoutAgent(s.allowed_symbols).analyze("EURUSD", candles_m15, quote, DataQuality.OK)
    news = NewsFinding(symbol="EURUSD", event_risk="LOW", blackout_active=False, evidence_quality="VERIFIED")
    sent = SentimentFinding(symbol="EURUSD", label="UNKNOWN")
    charts = ChartsAgent(s.pip_sizes, s.signal_cfg).analyze("EURUSD", candles_h4, candles_h1, candles_m15)

    proposal = await dec_agent.decide("cid-fail", "EURUSD", quote, scout, news, sent, charts, invoke_ai=True)
    assert proposal.action == Action.WAIT

    tg = TelegramService(s, repo)
    tg_res = await tg.send_message("TEST", "EURUSD", "Test alert")
    assert tg_res["status"] == "UNCONFIGURED"
    assert tg.get_status()["configured"] is False
    db.close()


def test_normalizer_marks_unclosed_candle_properly() -> None:
    norm = MarketDataNormalizer(["EURUSD"], {"EURUSD": 0.0001}, max_age_seconds=90)
    now = datetime(2026, 12, 1, 12, 10, tzinfo=timezone.utc)
    open_epoch = int(datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc).timestamp())
    bars, dq, _ = norm.normalize_candles(
        "EURUSD",
        Timeframe.M15,
        [{"time": open_epoch, "open": 1.08, "high": 1.082, "low": 1.079, "close": 1.081}],
        now=now,
    )
    assert dq == DataQuality.OK
    assert len(bars) == 1
    assert bars[0].is_closed is False


@pytest.mark.asyncio
async def test_sl_tp_hit_detection_and_clean_telegram_alerts() -> None:
    from backend.models import EntryZone, SetupType, Signal
    from backend.services import TelegramService

    s = Settings(db_path=":memory:", telegram_bot_token="", telegram_chat_id="")
    db = Database(":memory:")
    repo = Repository(db)
    orch = Orchestrator(s, repo)
    tg = TelegramService(s, repo)

    created = "2026-12-03T10:00:00Z"
    sig_buy = Signal(
        signal_id="sig-tp-1",
        correlation_id="cid-tp-1",
        symbol="EURUSD",
        action=Action.BUY,
        direction=Direction.BUY,
        setup_type=SetupType.ICT_SWEEP_OB_FVG,
        timeframe="M15",
        entry_zone=EntryZone(low=1.0835, high=1.0842),
        entry_price=1.0840,
        stop_loss=1.0810,
        take_profit=[1.0875, 1.0898, 1.0910],
        invalidation_reason="M15 close below 1.0810",
        planned_rr=2.5,
        five_factor_score=4,
        confluence_score=78,
        reasoning="Bullish sweep & H1 FVG alignment with MACD momentum.",
        status=SignalStatus.ACTIVE,
        created_at=created,
    )
    repo.save_signal(sig_buy)

    # Verify simplified readable Telegram format
    msg = tg.format_signal_markdown(sig_buy)
    assert "BUY EURUSD" in msg
    assert "*Entry:*" in msg
    assert "*Stop Loss:*" in msg
    assert "• TP1:" in msg
    assert "ICT Sweep + OB/FVG" in msg
    assert "ict_sweep_ob_fvg" not in msg

    # Price still between SL and TP -> no outcome yet
    assert SignalEngine.check_sl_tp_hit(sig_buy.model_dump(), 1.0855) is None

    # Pre-signal candle wick below SL must NOT false-trigger
    old_candle = NormalizedCandle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time="2026-12-03T09:45:00Z",
        close_time="2026-12-03T10:00:00Z",
        open=1.0820,
        high=1.0840,
        low=1.0790,
        close=1.0835,
        provider_timestamp="2026-12-03T09:45:00Z",
        received_at="2026-12-03T10:00:00Z",
    )
    assert SignalEngine.check_sl_tp_hit(sig_buy.model_dump(), 1.0850, post_candles=[old_candle]) is None

    # Live price hits TP1 -> marks TP_HIT and enqueues Telegram outcome once
    outcomes = await orch._check_active_signals_for_symbol("EURUSD", 1.0880)
    assert len(outcomes) == 1
    assert outcomes[0]["new_status"] == SignalStatus.TP_HIT.value
    assert outcomes[0]["hit_level"] == "TP1"

    rows_after = repo.get_signals(limit=10, symbol="EURUSD")
    assert rows_after[0]["status"] == SignalStatus.TP_HIT.value
    assert rows_after[0]["hit_level"] == "TP1"
    outbox = repo.get_telegram_outbox(limit=10)
    assert len(outbox) == 1
    assert outbox[0]["event_type"] == "TP_HIT"
    assert "TP HIT — EURUSD (BUY)" in outbox[0]["body_markdown"]

    # Idempotent: checking again must not duplicate alerts
    assert await orch._check_active_signals_for_symbol("EURUSD", 1.0890) == []
    assert len(repo.get_telegram_outbox(limit=10)) == 1

    # Also test SL_HIT on an active SELL signal
    sig_sell = Signal(
        signal_id="sig-sl-1",
        correlation_id="cid-sl-1",
        symbol="XAUUSD",
        action=Action.SELL,
        direction=Direction.SELL,
        setup_type=SetupType.TREND_PULLBACK,
        timeframe="M15",
        entry_price=3650.0,
        stop_loss=3665.0,
        take_profit=[3620.0, 3600.0],
        invalidation_reason="M15 close above 3665",
        planned_rr=2.0,
        five_factor_score=4,
        confluence_score=74,
        reasoning="Bearish rejection at H4 resistance.",
        status=SignalStatus.ACTIVE,
        created_at=created,
    )
    repo.save_signal(sig_sell)
    sl_outcomes = await orch._check_active_signals_for_symbol("XAUUSD", 3666.5)
    assert len(sl_outcomes) == 1
    assert sl_outcomes[0]["new_status"] == SignalStatus.SL_HIT.value
    outbox2 = repo.get_telegram_outbox(limit=10)
    assert len(outbox2) == 2
    assert {m["event_type"] for m in outbox2} == {"TP_HIT", "SL_HIT"}
    assert any("SL HIT — XAUUSD (SELL)" in m["body_markdown"] for m in outbox2)
    db.close()


@pytest.mark.asyncio
async def test_symbol_selection_persistence_and_orchestrator_filtering() -> None:
    from backend.models import MCPServerStatus, ThinkingEngineStatus

    s = Settings(db_path=":memory:")
    app = create_app(settings=s, start_loops=False)
    orch: Orchestrator = app.state.orchestrator
    db = app.state.db

    # Mock external MCP/CLI probes before hitting /api/overview so unit test never spawns slow stdio servers
    orch.tv_client.probe = AsyncMock(  # type: ignore[method-assign]
        return_value=MCPServerStatus(name="tradingview", configured=True, connected=True, status="CONNECTED", tool_count=78)
    )
    orch.cd_client.probe = AsyncMock(  # type: ignore[method-assign]
        return_value=MCPServerStatus(name="chrome-devtools", configured=True, connected=False, status="DISCONNECTED")
    )
    orch.tv_client.check_cdp = AsyncMock(return_value=(True, [], ""))  # type: ignore[method-assign]
    orch.ai_worker.probe = AsyncMock(  # type: ignore[method-assign]
        return_value=ThinkingEngineStatus(status="OPERATIONAL", operational=True, cli_available=True)
    )
    client = TestClient(app)

    # Default selection includes all 8 allowlisted pairs
    res_ov = client.get("/api/overview")
    assert res_ov.status_code == 200
    assert res_ov.json()["selected_symbols"] == s.allowed_symbols

    # Select subset of pairs
    res_sel = client.post("/api/symbols/selection", json={"symbols": ["EURUSD", "XAUUSD"]})
    assert res_sel.status_code == 200
    assert res_sel.json()["selected_symbols"] == ["EURUSD", "XAUUSD"]
    assert client.get("/api/markets").json()["selected_symbols"] == ["EURUSD", "XAUUSD"]

    # Reject non-allowlisted symbol
    res_bad = client.post("/api/symbols/selection", json={"symbols": ["BTCUSD"]})
    assert res_bad.status_code == 400

    # Verify Orchestrator only fetches selected symbols
    fetched: list[str] = []

    async def fake_fetch_bundle(tv_symbol: str, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        fetched.append(tv_symbol)
        raise RuntimeError("stop after recording call")

    orch.tv_client.fetch_symbol_bundle = fake_fetch_bundle  # type: ignore[method-assign]
    cycle_res = await orch.run_full_cycle(trigger_source="TEST", force=True)
    assert cycle_res["symbols_scanned"] == 2
    assert fetched == ["FX:EURUSD", "OANDA:XAUUSD"]

    # Deselect all -> scans 0 pairs cleanly
    res_none = client.post("/api/symbols/selection", json={"symbols": []})
    assert res_none.status_code == 200
    assert res_none.json()["selected_symbols"] == []
    cycle_empty = await orch.run_full_cycle(trigger_source="TEST", force=True)
    assert cycle_empty["symbols_scanned"] == 0
    db.close()


