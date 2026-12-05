"""Master Continuous Orchestrator for DDA Agent (singleton loop, 15m cadence, backoff)."""
from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Coroutine
from uuid import uuid4

from backend.adapters import (
    ChromeDevToolsMCPClient,
    MarketDataNormalizer,
    NewsAdapter,
    SentimentAdapter,
    TradingViewMCPClient,
)
from backend.agents import (
    ChartsAgent,
    DecisionAgent,
    NewsAgent,
    RiskAgent,
    ScoutAgent,
    SentimentAgent,
)
from backend.config import Settings
from backend.database import Repository
from backend.models import (
    Action,
    ChartFinding,
    DataQuality,
    DecisionProposal,
    NormalizedCandle,
    QuoteSnapshot,
    ScoutFinding,
    Signal,
    SignalStatus,
    Timeframe,
    utc_iso,
)
from backend.services import (
    AIReasoningWorker,
    ExecutionGateway,
    HealthService,
    LearningEngine,
    SignalEngine,
    TelegramService,
    VolumeProfileFetcher,
)
from .state_machine import PipelineStateTracker


class Orchestrator:
    """Coordinates market data, six agents, validation, Telegram, and live dashboard state."""

    def __init__(self, settings: Settings, repo: Repository):
        self.settings = settings
        self.repo = repo

        self.tv_client = TradingViewMCPClient(settings)
        self.cd_client = ChromeDevToolsMCPClient(settings)
        self.normalizer = MarketDataNormalizer(
            allowed_symbols=settings.allowed_symbols,
            pip_sizes=settings.pip_sizes,
            max_age_seconds=settings.market_data_max_age_seconds,
        )
        self.news_adapter = NewsAdapter()
        self.sentiment_adapter = SentimentAdapter(settings)

        self.execution_gateway = ExecutionGateway()
        self.ai_worker = AIReasoningWorker(settings, repo)
        self.learning_engine = LearningEngine(self.ai_worker, repo)
        self.volume_profile_fetcher = VolumeProfileFetcher(self.tv_client, repo)
        self.telegram = TelegramService(settings, repo)
        self.health_service = HealthService(
            settings=settings,
            repo=repo,
            tv_client=self.tv_client,
            cd_client=self.cd_client,
            ai_worker=self.ai_worker,
            telegram=self.telegram,
            execution_gateway=self.execution_gateway,
        )

        ind_cfg = settings.signal_cfg.get("indicators", {})
        blackout_cfg = settings.risk_cfg.get("event_blackout", {})
        self.scout_agent = ScoutAgent(
            allowed_symbols=settings.allowed_symbols,
            atr_period=int(ind_cfg.get("atr_period", 14)),
        )
        self.news_agent = NewsAgent(
            adapter=self.news_adapter,
            pre_minutes=int(blackout_cfg.get("high_impact_minutes_before", 20)),
            post_minutes=int(blackout_cfg.get("high_impact_minutes_after", 15)),
        )
        self.sentiment_agent = SentimentAgent(self.sentiment_adapter)
        self.charts_agent = ChartsAgent(pip_sizes=settings.pip_sizes, signal_cfg=settings.signal_cfg)
        self.risk_agent = RiskAgent(
            allowed_symbols=settings.allowed_symbols,
            risk_cfg=settings.risk_cfg,
            max_age_seconds=settings.market_data_max_age_seconds,
        )
        self.decision_agent = DecisionAgent(
            ai_worker=self.ai_worker,
            allowed_symbols=settings.allowed_symbols,
            min_rr=float(settings.risk_cfg.get("minimum_risk_reward", 1.5)),
        )
        self.signal_engine = SignalEngine(
            allowed_symbols=settings.allowed_symbols,
            signal_cfg=settings.signal_cfg,
        )

        self.tracker = PipelineStateTracker(cycle_interval_seconds=settings.analysis_cycle_seconds)
        self._cycle_lock = asyncio.Lock()
        self._scan_trigger = asyncio.Event()
        self._stop_event = asyncio.Event()
        self._loop_task: asyncio.Task[None] | None = None
        self._health_task: asyncio.Task[None] | None = None
        self._dedup_candles: set[tuple[str, str, str]] = set()
        self._paused = False
        self._consecutive_failures = 0
        self._broadcaster: Callable[[dict[str, Any]], Coroutine[Any, Any, None]] | None = None

    def set_broadcaster(self, fn: Callable[[dict[str, Any]], Coroutine[Any, Any, None]]) -> None:
        self._broadcaster = fn

    async def _broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        if self._broadcaster is not None:
            try:
                await self._broadcaster({"type": event_type, "timestamp": utc_iso(), "payload": payload})
            except Exception:
                pass

    def is_paused(self) -> bool:
        return self._paused

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        self.tracker.state.paused = paused
        self.repo.add_system_event(
            "WARNING" if paused else "INFO",
            "Orchestrator",
            f"Orchestrator {'PAUSED' if paused else 'RESUMED'} by operator.",
        )

    def start_background_loops(self) -> None:
        """Start singleton health monitor and 15-minute analysis loops."""
        if self._health_task is None or self._health_task.done():
            self._health_task = asyncio.create_task(self._health_loop(), name="dda-health-loop")
        if self._loop_task is None or self._loop_task.done():
            self._loop_task = asyncio.create_task(self._analysis_loop(), name="dda-orchestrator-loop")

    async def stop_background_loops(self) -> None:
        self._stop_event.set()
        self._scan_trigger.set()
        for task in (self._loop_task, self._health_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        await self.tv_client.close()
        await self.cd_client.close()

    def trigger_immediate_scan(self) -> None:
        self._scan_trigger.set()

    async def _health_loop(self) -> None:
        interval = self.settings.health_check_interval_seconds
        while not self._stop_event.is_set():
            try:
                health = await self.health_service.run_probe()
                self._sync_infra_nodes(health)
                await self._broadcast("health_update", health.model_dump())

                if health.tradingview_mcp.connected and not self._cycle_lock.locked():
                    if self.repo.get_signals(limit=1, status=SignalStatus.ACTIVE.value):
                        async with self._cycle_lock:
                            await self._monitor_remaining_active_signals()

                if self.telegram.configured:
                    await self.telegram.poll_commands(
                        {
                            "/status": self._tg_status,
                            "/scan": self._tg_scan,
                            "/pause": self._tg_pause,
                            "/kill": self._tg_kill,
                            "/help": self._tg_help,
                        }
                    )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.repo.add_system_event("ERROR", "HealthMonitor", f"Health loop error: {exc}")

            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    async def _analysis_loop(self) -> None:
        # Initial brief delay to let server finish startup, then run immediately
        await asyncio.sleep(1.5)
        while not self._stop_event.is_set():
            force = self._scan_trigger.is_set()
            self._scan_trigger.clear()

            # NEW: Check manual start control - only run when system is active
            system_active = self.repo.get_system_active()

            if not system_active and not force:
                # System not manually started - skip analysis
                try:
                    await asyncio.wait_for(self._scan_trigger.wait(), timeout=30)
                    continue
                except asyncio.TimeoutError:
                    continue

            if not self._paused or force:
                try:
                    await self.run_full_cycle(trigger_source="MANUAL" if force else "SCHEDULED_15M", force=force)
                    self._consecutive_failures = 0
                except Exception as exc:
                    self._consecutive_failures += 1
                    backoff = min(30 * (2 ** min(self._consecutive_failures, 4)), 300)
                    self.repo.add_system_event(
                        "ERROR",
                        "Orchestrator",
                        f"Cycle failed ({exc}); backing off {backoff}s before retry.",
                    )
                    try:
                        await asyncio.wait_for(self._scan_trigger.wait(), timeout=backoff)
                        continue
                    except asyncio.TimeoutError:
                        continue

            try:
                await asyncio.wait_for(self._scan_trigger.wait(), timeout=self.settings.analysis_cycle_seconds)
            except asyncio.TimeoutError:
                continue

    def _sync_infra_nodes(self, health: Any) -> None:
        self.tracker.update_node(
            "tradingview_mcp",
            "SUCCESS" if health.tradingview_mcp.connected else ("WARN" if health.tradingview_mcp.status == "DEGRADED" else "ERROR"),
            f"{health.tradingview_mcp.status} ({health.tradingview_mcp.tool_count} tools)",
        )
        self.tracker.update_node(
            "chrome_devtools_mcp",
            "SUCCESS" if health.chrome_devtools_mcp.connected else ("WARN" if health.chrome_devtools_mcp.status == "DEGRADED" else "ERROR"),
            f"{health.chrome_devtools_mcp.status} ({health.chrome_devtools_mcp.tool_count} tools)",
        )
        self.tracker.update_node(
            "antigravity_engine",
            "SUCCESS" if health.antigravity_cli.operational else ("WARN" if health.antigravity_cli.cli_available else "ERROR"),
            f"{health.antigravity_cli.status} (agy {health.antigravity_cli.cli_version or 'unknown'} • {health.antigravity_cli.model})",
        )

    async def run_full_cycle(self, trigger_source: str = "MANUAL", force: bool = False) -> dict[str, Any]:
        """Run one complete cycle across all 8 configured instruments."""
        if self._cycle_lock.locked():
            return {"status": "ALREADY_RUNNING", "cycle_id": self.tracker.state.cycle_id}

        async with self._cycle_lock:
            cycle_id = str(uuid4())
            started_at = utc_iso()
            t0 = time.perf_counter()
            self.tracker.start_cycle(cycle_id)
            self.tracker.state.kill_switch_active = self.repo.get_kill_switch()
            self.tracker.state.paused = self._paused

            health = await self.health_service.run_probe()
            self._sync_infra_nodes(health)
            await self._broadcast("pipeline_update", self.tracker.state.model_dump())

            symbols_scanned = 0
            signals_generated = 0
            no_trade_count = 0
            rejected_count = 0
            results: list[dict[str, Any]] = []

            if not health.tradingview_mcp.connected:
                err_msg = health.tradingview_mcp.last_error or "TradingView MCP or Chrome CDP 9222 disconnected"
                self.tracker.update_node("market_data", "ERROR", err_msg)
                for nid in (
                    "data_validation",
                    "bot_01_scout",
                    "bot_02_news",
                    "bot_03_sentiment",
                    "bot_04_charts",
                    "confluence",
                    "bot_06_decision",
                    "bot_05_risk",
                    "signal_validation",
                    "telegram",
                ):
                    self.tracker.update_node(nid, "SKIPPED", "Waiting for TradingView MCP connection")
                self.tracker.update_node("dashboard", "WARN", "Dashboard showing offline MCP diagnostics")
                self.tracker.finish_cycle()
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                self.repo.add_system_event("WARNING", "Orchestrator", f"Cycle skipped: {err_msg}", correlation_id=cycle_id)
                self.repo.save_pipeline_run(
                    cycle_id,
                    trigger_source,
                    "WAITING_FOR_MCP",
                    0,
                    0,
                    0,
                    0,
                    duration_ms,
                    [n.model_dump() for n in self.tracker.state.nodes],
                    started_at,
                    utc_iso(),
                )
                await self._broadcast("pipeline_update", self.tracker.state.model_dump())
                return {"cycle_id": cycle_id, "status": "WAITING_FOR_MCP", "error": err_msg}

            # Optional Chrome DevTools browser diagnostics once per cycle
            if health.chrome_devtools_mcp.connected:
                cd_t0 = time.perf_counter()
                diag = await self.cd_client.inspect_browser()
                self.tracker.update_node(
                    "chrome_devtools_mcp",
                    "SUCCESS" if diag.get("success") else "WARN",
                    "Browser page/console verified via CDP 9222" if diag.get("success") else str(diag.get("error", "")),
                    (time.perf_counter() - cd_t0) * 1000.0,
                )

            selected_symbols = self.repo.get_selected_symbols(self.settings.allowed_symbols)
            if not selected_symbols:
                await self._monitor_remaining_active_signals()
                self.tracker.update_node("market_data", "IDLE", "0 pairs selected in Dashboard Pair Selector")
                for nid in (
                    "data_validation",
                    "bot_01_scout",
                    "bot_02_news",
                    "bot_03_sentiment",
                    "bot_04_charts",
                    "confluence",
                    "bot_06_decision",
                    "bot_05_risk",
                    "signal_validation",
                    "telegram",
                ):
                    self.tracker.update_node(nid, "SKIPPED", "No analysis pairs selected")
                self.tracker.update_node("dashboard", "SUCCESS", "0/8 pairs selected for analysis")
                self.tracker.finish_cycle()
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                self.repo.save_pipeline_run(
                    cycle_id,
                    trigger_source,
                    "COMPLETED",
                    0,
                    0,
                    0,
                    0,
                    duration_ms,
                    [n.model_dump() for n in self.tracker.state.nodes],
                    started_at,
                    utc_iso(),
                )
                self.repo.add_system_event(
                    "INFO",
                    "Orchestrator",
                    f"Cycle skipped ({trigger_source}): 0 analysis pairs selected.",
                    correlation_id=cycle_id,
                )
                await self._broadcast("cycle_completed", {"cycle_id": cycle_id, "results": []})
                return {
                    "cycle_id": cycle_id,
                    "status": "COMPLETED",
                    "symbols_scanned": 0,
                    "signals_generated": 0,
                    "no_trade_count": 0,
                    "rejected_count": 0,
                    "duration_ms": duration_ms,
                    "results": [],
                }

            symbol_map = self.settings.provider_symbol_map
            tv_cfg = self.settings.runtime_cfg.get("tradingview_mcp", {})
            bars_by_tf = {
                "H4": int(tv_cfg.get("bars_h4", 60)),
                "H1": int(tv_cfg.get("bars_h1", 80)),
                "M15": int(tv_cfg.get("bars_m15", 100)),
            }

            scanned_set: set[str] = set()
            for symbol in selected_symbols:
                tv_sym = symbol_map.get(symbol)
                if not tv_sym:
                    self.repo.add_system_event("ERROR", "Orchestrator", f"Missing provider symbol mapping for {symbol}")
                    continue

                self.tracker.state.current_symbol = symbol
                scanned_set.add(symbol)
                sig = await self._scan_single_symbol(cycle_id, symbol, tv_sym, bars_by_tf, force=force)
                symbols_scanned += 1
                if sig is not None:
                    if sig.status == SignalStatus.ACTIVE:
                        signals_generated += 1
                    elif sig.status == SignalStatus.REJECTED:
                        rejected_count += 1
                    else:
                        no_trade_count += 1
                    results.append({"symbol": symbol, "action": sig.action.value, "status": sig.status.value, "score": sig.confluence_score})
                await self._broadcast("pipeline_update", self.tracker.state.model_dump())

            await self._monitor_remaining_active_signals(exclude_symbols=scanned_set)

            self.tracker.update_node(
                "dashboard",
                "SUCCESS",
                f"Updated {symbols_scanned}/{len(self.settings.allowed_symbols)} selected instruments",
            )
            self.tracker.finish_cycle()
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            self.repo.save_pipeline_run(
                cycle_id,
                trigger_source,
                "COMPLETED",
                symbols_scanned,
                signals_generated,
                no_trade_count,
                rejected_count,
                duration_ms,
                [n.model_dump() for n in self.tracker.state.nodes],
                started_at,
                utc_iso(),
            )
            self.repo.add_system_event(
                "INFO",
                "Orchestrator",
                f"Cycle completed ({trigger_source}): scanned={symbols_scanned}, signals={signals_generated}, no_trade={no_trade_count}, rejected={rejected_count}, duration={duration_ms}ms",
                correlation_id=cycle_id,
            )
            await self._broadcast("cycle_completed", {"cycle_id": cycle_id, "results": results})
            return {
                "cycle_id": cycle_id,
                "status": "COMPLETED",
                "symbols_scanned": symbols_scanned,
                "signals_generated": signals_generated,
                "no_trade_count": no_trade_count,
                "rejected_count": rejected_count,
                "duration_ms": duration_ms,
                "results": results,
            }

    async def _scan_single_symbol(
        self,
        cycle_id: str,
        symbol: str,
        tv_symbol: str,
        bars_by_tf: dict[str, int],
        force: bool = False,
    ) -> Signal | None:
        corr_id = f"{cycle_id}:{symbol}"

        # 1. MARKET DATA
        self.tracker.state.current_stage = "MARKET_DATA"
        self.tracker.update_node("market_data", "RUNNING", f"Fetching {tv_symbol} H4/H1/M15 from TradingView MCP")
        t_md = time.perf_counter()
        try:
            bundle = await self.tv_client.fetch_symbol_bundle(tv_symbol, self.settings.tv_resolutions, bars_by_tf)
            self.tracker.update_node(
                "market_data",
                "SUCCESS",
                f"{symbol} H4/H1/M15 bars fetched",
                (time.perf_counter() - t_md) * 1000.0,
            )
        except Exception as exc:
            self.tracker.update_node("market_data", "ERROR", f"{symbol} fetch error: {exc}", (time.perf_counter() - t_md) * 1000.0)
            self.repo.add_system_event("ERROR", "MarketData", f"TradingView MCP failed for {symbol}: {exc}", correlation_id=corr_id)
            return None

        # 2. DATA VALIDATION
        self.tracker.state.current_stage = "DATA_VALIDATION"
        t_val = time.perf_counter()
        raw_candles = bundle["candles"]
        quote = self.normalizer.normalize_quote(symbol, tv_symbol, bundle.get("quote", {}))

        norm_map: dict[str, list[NormalizedCandle]] = {}
        overall_dq = quote.data_quality
        dq_reasons: list[str] = []

        for tf_enum in (Timeframe.H4, Timeframe.H1, Timeframe.M15):
            bars, dq, msg = self.normalizer.normalize_candles(symbol, tf_enum, raw_candles.get(tf_enum.value, []), quote.exchange or "TradingView")
            norm_map[tf_enum.value] = bars
            if dq != DataQuality.OK:
                overall_dq = dq
                dq_reasons.append(msg)
            elif bars:
                self.repo.save_candles(bars[-30:])

        quote.data_quality = overall_dq
        self.tracker.update_node(
            "data_validation",
            "SUCCESS" if overall_dq == DataQuality.OK else "WARN",
            f"{symbol}: {overall_dq.value}" + (f" ({'; '.join(dq_reasons)})" if dq_reasons else ""),
            (time.perf_counter() - t_val) * 1000.0,
        )

        # Monitor any open ACTIVE signal for this symbol before dedup early-exit
        if quote.data_quality == DataQuality.OK and quote.last > 0:
            await self._check_active_signals_for_symbol(
                symbol,
                quote.last,
                post_candles=norm_map.get("M15", []),
                corr_id=corr_id,
            )

        # Deduplicate closed M15 candle on scheduled cycles
        m15_closed = [c for c in norm_map.get("M15", []) if c.is_closed]
        last_closed_ts = m15_closed[-1].close_time if m15_closed else ""
        dedup_key = (symbol, "M15", last_closed_ts)
        if not force and last_closed_ts and dedup_key in self._dedup_candles:
            # Still update snapshot prices for dashboard freshness
            snap_ind = {"atr_14": 0.0, "rsi_14": 50.0, "macd_line": 0.0, "macd_signal": 0.0, "macd_hist": 0.0}
            self.repo.upsert_market_snapshot(quote, snap_ind, "NEUTRAL", "NEUTRAL", "NEUTRAL", {"dedup_skipped": True})
            return None

        # 3. SIX AGENTS (Scout -> News & Sentiment -> Charts)
        self.tracker.state.current_stage = "SIX_AGENTS"

        t_b1 = time.perf_counter()
        scout = self.scout_agent.analyze(symbol, norm_map.get("M15", []), quote, overall_dq)
        b1_ms = (time.perf_counter() - t_b1) * 1000.0
        self.tracker.update_node("bot_01_scout", "SUCCESS" if scout.data_quality == DataQuality.OK else "WARN", f"{symbol} score={scout.candidate_score}", b1_ms)
        self.repo.save_agent_run(corr_id, symbol, "BOT_01_SCOUT", "SUCCESS", b1_ms, f"score={scout.candidate_score}", scout.model_dump())

        t_b23 = time.perf_counter()
        news_res, sent_res = await asyncio.gather(
            self.news_agent.analyze(symbol),
            self.sentiment_agent.analyze(symbol),
        )
        b23_ms = (time.perf_counter() - t_b23) * 1000.0
        self.tracker.update_node("bot_02_news", "SUCCESS" if news_res.evidence_quality == "VERIFIED" else "WARN", f"{symbol} risk={news_res.event_risk} blackout={news_res.blackout_active}", b23_ms)
        self.tracker.update_node("bot_03_sentiment", "SUCCESS" if sent_res.label != "UNKNOWN" else "WARN", f"{symbol} {sent_res.label}", b23_ms)
        self.repo.save_agent_run(corr_id, symbol, "BOT_02_NEWS", news_res.evidence_quality, b23_ms, f"risk={news_res.event_risk}", news_res.model_dump())
        self.repo.save_agent_run(corr_id, symbol, "BOT_03_SENTIMENT", sent_res.label, b23_ms, f"coverage={sent_res.source_coverage}", sent_res.model_dump())

        t_b4 = time.perf_counter()
        charts = self.charts_agent.analyze(
            symbol,
            norm_map.get("H4", []),
            norm_map.get("H1", []),
            norm_map.get("M15", []),
            tv_studies=bundle.get("studies", []),
        )
        b4_ms = (time.perf_counter() - t_b4) * 1000.0
        self.tracker.update_node(
            "bot_04_charts",
            "SUCCESS" if charts.setup_candidate else "IDLE",
            f"{symbol} H4={charts.h4_structure} H1={charts.h1_structure} M15={charts.m15_structure} setup={charts.setup_type.value}",
            b4_ms,
        )
        self.repo.save_agent_run(corr_id, symbol, "BOT_04_CHARTS", "SUCCESS", b4_ms, f"bias={charts.htf_bias} dir={charts.direction}", charts.model_dump())

        # Save live market snapshot with technical & ICT summary
        self.repo.upsert_market_snapshot(
            quote,
            charts.indicators,
            charts.h4_structure,
            charts.h1_structure,
            charts.m15_structure,
            {
                "htf_bias": charts.htf_bias,
                "bos": charts.bos_events,
                "choch": charts.choch_events,
                "sweeps": charts.liquidity_sweeps,
                "fvg_count": len(charts.fvgs),
                "ob_count": len(charts.order_blocks),
                "ote_zone": charts.ote_zone,
                "setup_candidate": charts.setup_candidate,
                "setup_type": charts.setup_type.value,
                "direction": charts.direction.value if charts.direction else None,
                "risk_reward": charts.risk_reward,
                "scout_score": scout.candidate_score,
                "session": scout.session,
            },
        )

        # 4. CONFLUENCE + VOLUME PROFILE + BOT 06 ANTIGRAVITY DECISION
        self.tracker.state.current_stage = "CONFLUENCE"
        t_conf = time.perf_counter()
        five_score, _ = self.signal_engine._compute_five_factor(scout, news_res, sent_res, charts)
        conf_score, _ = self.signal_engine._compute_weighted_score(scout, news_res, sent_res, charts)
        self.tracker.update_node(
            "confluence",
            "SUCCESS" if conf_score >= self.signal_engine.weighted_min else "IDLE",
            f"{symbol} {five_score}/5 ({conf_score}/100)",
            (time.perf_counter() - t_conf) * 1000.0,
        )

        # NEW: Fetch Volume Profile for AGY analysis
        volume_profile = None
        if charts.setup_candidate and overall_dq == DataQuality.OK:
            try:
                volume_profile = await self.volume_profile_fetcher.fetch_volume_profile(tv_symbol, symbol, "H1")
            except Exception as vp_exc:
                self.repo.add_system_event("WARNING", "VolumeProfile", f"VP fetch failed for {symbol}: {vp_exc}", correlation_id=corr_id)

        t_b6 = time.perf_counter()
        should_invoke_ai = charts.setup_candidate and overall_dq == DataQuality.OK and conf_score >= 45
        decision = await self.decision_agent.decide(
            corr_id,
            symbol,
            quote,
            scout,
            news_res,
            sent_res,
            charts,
            volume_profile=volume_profile,
            invoke_ai=should_invoke_ai,
        )
        b6_ms = (time.perf_counter() - t_b6) * 1000.0
        self.tracker.update_node("bot_06_decision", "SUCCESS", f"{symbol} -> {decision.action.value} ({decision.model_id})", b6_ms)
        self.repo.save_agent_run(corr_id, symbol, "BOT_06_DECISION", decision.action.value, b6_ms, decision.thesis[:140], decision.model_dump())

        # 5. BOT 05 RISK ANALYSIS
        self.tracker.state.current_stage = "RISK_ANALYSIS"
        t_b5 = time.perf_counter()
        risk = self.risk_agent.evaluate(
            symbol=symbol,
            quote=quote,
            chart=charts,
            news=news_res,
            kill_switch_active=self.repo.get_kill_switch(),
            proposed_direction=decision.direction,
            entry_price=decision.entry,
            stop_loss=decision.stop_loss,
            targets=decision.take_profit,
        )
        b5_ms = (time.perf_counter() - t_b5) * 1000.0
        self.tracker.update_node(
            "bot_05_risk",
            "SUCCESS" if risk.approved else ("WARN" if decision.action in {Action.WAIT, Action.SKIP} else "ERROR"),
            f"{symbol} approved={risk.approved} ({', '.join(risk.reason_codes[:2])})",
            b5_ms,
        )
        self.repo.save_agent_run(corr_id, symbol, "BOT_05_RISK", "APPROVED" if risk.approved else "VETOED", b5_ms, ", ".join(risk.reason_codes), risk.model_dump())

        # 6. SIGNAL VALIDATION
        self.tracker.state.current_stage = "SIGNAL_VALIDATION"
        t_sig = time.perf_counter()
        signal = self.signal_engine.evaluate(
            correlation_id=corr_id,
            symbol=symbol,
            quote=quote,
            scout=scout,
            news=news_res,
            sentiment=sent_res,
            charts=charts,
            decision=decision,
            risk=risk,
        )
        self.repo.save_signal(signal)
        self.tracker.update_node(
            "signal_validation",
            "SUCCESS" if signal.status == SignalStatus.ACTIVE else ("WARN" if signal.status == SignalStatus.REJECTED else "IDLE"),
            f"{symbol} {signal.action.value} [{signal.status.value}] score={signal.confluence_score}/100",
            (time.perf_counter() - t_sig) * 1000.0,
        )

        if last_closed_ts:
            self._dedup_candles.add(dedup_key)

        # 7. TELEGRAM DISPATCH
        self.tracker.state.current_stage = "TELEGRAM"
        t_tg = time.perf_counter()
        tg_res = await self.telegram.dispatch_signal(signal)
        tg_status = tg_res.get("status", "SKIPPED_NO_TRADE")
        self.tracker.update_node(
            "telegram",
            "SUCCESS" if tg_status in {"SENT", "SKIPPED_NO_TRADE"} else "WARN",
            f"{symbol} dispatch={tg_status}",
            (time.perf_counter() - t_tg) * 1000.0,
        )

        await self._broadcast("signal_created", signal.model_dump())
        return signal

    async def _check_active_signals_for_symbol(
        self,
        symbol: str,
        current_price: float | None,
        post_candles: list[NormalizedCandle] | None = None,
        corr_id: str = "",
    ) -> list[dict[str, Any]]:
        """Transition any ACTIVE signal that reached SL or TP and dispatch Telegram alerts."""
        active_rows = self.repo.get_signals(limit=100, status=SignalStatus.ACTIVE.value, symbol=symbol)
        outcomes: list[dict[str, Any]] = []
        for sig_data in active_rows:
            hit = self.signal_engine.check_sl_tp_hit(sig_data, current_price, post_candles=post_candles)
            if not hit:
                continue
            closed_at = utc_iso()
            updated = self.repo.update_signal_outcome(
                signal_id=sig_data["signal_id"],
                new_status=hit["new_status"],
                hit_price=hit["hit_price"],
                hit_level=hit["hit_level"],
                closed_at=closed_at,
                outcome_reason=hit["reason"],
            )
            self.repo.add_system_event(
                "INFO",
                "SignalMonitor",
                f"{symbol} {hit['new_status']}: {hit['reason']}",
                correlation_id=corr_id or sig_data.get("correlation_id", ""),
            )
            await self.telegram.dispatch_signal_outcome(
                sig_data,
                hit["new_status"],
                hit["hit_price"],
                hit["hit_level"],
                closed_at,
            )

            # NEW: Generate learning lesson from this outcome
            try:
                await self.learning_engine.generate_lesson_from_outcome(
                    signal_id=sig_data["signal_id"],
                    signal_data=sig_data,
                    outcome=hit["new_status"],
                    hit_price=hit["hit_price"],
                    hit_level=hit["hit_level"],
                )
            except Exception as learn_exc:
                self.repo.add_system_event(
                    "WARNING",
                    "LearningEngine",
                    f"Failed to generate lesson for {symbol} {hit['new_status']}: {learn_exc}",
                    correlation_id=corr_id or sig_data.get("correlation_id", ""),
                )

            await self._broadcast("signal_updated", updated or sig_data)
            outcomes.append({"signal_id": sig_data["signal_id"], **hit})
        return outcomes

    async def _monitor_remaining_active_signals(self, exclude_symbols: set[str] | None = None) -> None:
        """Check open ACTIVE signals on symbols not scanned in the current pass."""
        active_all = self.repo.get_signals(limit=100, status=SignalStatus.ACTIVE.value)
        excluded = exclude_symbols or set()
        pending_syms = sorted({str(s["symbol"]) for s in active_all if str(s.get("symbol", "")) not in excluded})
        for sym in pending_syms:
            tv_sym = self.settings.provider_symbol_map.get(sym)
            if not tv_sym:
                continue
            try:
                raw_q = await self.tv_client.fetch_quote(tv_sym)
                quote = self.normalizer.normalize_quote(sym, tv_sym, raw_q)
                if quote.data_quality == DataQuality.OK and quote.last > 0:
                    await self._check_active_signals_for_symbol(sym, quote.last)
            except Exception as exc:
                self.repo.add_system_event("WARNING", "SignalMonitor", f"SL/TP monitor skipped {sym}: {exc}")

    async def _tg_status(self) -> str:
        h = self.health_service.get_latest()
        if not h:
            h = await self.health_service.run_probe()
        selected = self.repo.get_selected_symbols(self.settings.allowed_symbols)
        active_cnt = len(self.repo.get_signals(limit=50, status=SignalStatus.ACTIVE.value))
        return (
            f"📊 *DDA AGENT STATUS*\n\n"
            f"*Health:* {h.overall_status} ({h.execution_mode})\n"
            f"*TradingView MCP:* {h.tradingview_mcp.status} | *CDP:* {'OK' if h.cdp_connected else 'OFFLINE'}\n"
            f"*Chrome DevTools:* {h.chrome_devtools_mcp.status}\n"
            f"*AI Engine:* {h.antigravity_cli.status} ({h.antigravity_cli.model})\n"
            f"*Active Pairs:* {len(selected)}/{len(self.settings.allowed_symbols)}\n"
            f"*Open Active Signals:* {active_cnt}\n"
            f"*Kill Switch:* {'ON' if self.repo.get_kill_switch() else 'OFF'} | *Paused:* {'YES' if self._paused else 'NO'}"
        )

    async def _tg_scan(self) -> str:
        self.trigger_immediate_scan()
        return "Manual multi-instrument market scan triggered."

    async def _tg_pause(self) -> str:
        self.set_paused(True)
        return "Scheduled scans PAUSED via Telegram command."

    async def _tg_kill(self) -> str:
        self.repo.set_kill_switch(True)
        self.tracker.state.kill_switch_active = True
        return "EMERGENCY KILL SWITCH ACTIVATED. All new signal approvals blocked."

    async def _tg_help(self) -> str:
        return "Commands: `/status`, `/scan`, `/pause`, `/kill`, `/help` (SIGNAL-ONLY MODE)."
