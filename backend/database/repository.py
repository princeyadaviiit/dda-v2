"""Repository layer for all SQLite persistence and audit queries."""
from __future__ import annotations

import json
from typing import Any

from backend.models import NormalizedCandle, QuoteSnapshot, Signal, utc_iso
from .db import Database


class Repository:
    def __init__(self, db: Database):
        self.db = db

    def save_candles(self, candles: list[NormalizedCandle]) -> int:
        if not candles:
            return 0
        with self.db.session() as conn:
            conn.executemany(
                """
                INSERT INTO candles (
                    symbol, timeframe, open_time, close_time, open, high, low, close,
                    tick_volume, is_closed, provider_timestamp, received_at, source_tool
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, timeframe, open_time) DO UPDATE SET
                    close_time=excluded.close_time,
                    open=excluded.open,
                    high=excluded.high,
                    low=excluded.low,
                    close=excluded.close,
                    tick_volume=excluded.tick_volume,
                    is_closed=excluded.is_closed,
                    provider_timestamp=excluded.provider_timestamp,
                    received_at=excluded.received_at
                """,
                [
                    (
                        c.symbol,
                        c.timeframe.value,
                        c.open_time,
                        c.close_time,
                        c.open,
                        c.high,
                        c.low,
                        c.close,
                        c.tick_volume,
                        1 if c.is_closed else 0,
                        c.provider_timestamp,
                        c.received_at,
                        c.source_tool,
                    )
                    for c in candles
                ],
            )
        return len(candles)

    def get_candles(self, symbol: str, timeframe: str, limit: int = 100) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                """
                SELECT symbol, timeframe, open_time, close_time, open, high, low, close,
                       tick_volume, is_closed, provider_timestamp, received_at, source_tool
                FROM candles
                WHERE symbol = ? AND timeframe = ?
                ORDER BY open_time DESC
                LIMIT ?
                """,
                (symbol, timeframe, limit),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def upsert_market_snapshot(
        self,
        quote: QuoteSnapshot,
        indicators: dict[str, Any],
        h4_trend: str,
        h1_trend: str,
        m15_trend: str,
        analysis: dict[str, Any],
    ) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO market_snapshots (
                    symbol, chart_symbol, exchange, last_price, bid, ask, spread_pips,
                    atr_14, rsi_14, macd_line, macd_signal, macd_hist,
                    h4_trend, h1_trend, m15_trend, data_quality, data_age_seconds,
                    provider_timestamp, updated_at, analysis_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    chart_symbol=excluded.chart_symbol,
                    exchange=excluded.exchange,
                    last_price=excluded.last_price,
                    bid=excluded.bid,
                    ask=excluded.ask,
                    spread_pips=excluded.spread_pips,
                    atr_14=excluded.atr_14,
                    rsi_14=excluded.rsi_14,
                    macd_line=excluded.macd_line,
                    macd_signal=excluded.macd_signal,
                    macd_hist=excluded.macd_hist,
                    h4_trend=excluded.h4_trend,
                    h1_trend=excluded.h1_trend,
                    m15_trend=excluded.m15_trend,
                    data_quality=excluded.data_quality,
                    data_age_seconds=excluded.data_age_seconds,
                    provider_timestamp=excluded.provider_timestamp,
                    updated_at=excluded.updated_at,
                    analysis_json=excluded.analysis_json
                """,
                (
                    quote.symbol,
                    quote.chart_symbol,
                    quote.exchange,
                    quote.last,
                    quote.bid,
                    quote.ask,
                    quote.spread_pips,
                    float(indicators.get("atr_14", 0.0)),
                    float(indicators.get("rsi_14", 50.0)),
                    float(indicators.get("macd_line", 0.0)),
                    float(indicators.get("macd_signal", 0.0)),
                    float(indicators.get("macd_hist", 0.0)),
                    h4_trend,
                    h1_trend,
                    m15_trend,
                    quote.data_quality.value,
                    quote.data_age_seconds,
                    quote.provider_timestamp,
                    utc_iso(),
                    json.dumps(analysis),
                ),
            )

    def get_market_snapshots(self) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM market_snapshots ORDER BY symbol ASC"
            ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["analysis"] = json.loads(item.pop("analysis_json", "{}"))
            except json.JSONDecodeError:
                item["analysis"] = {}
            results.append(item)
        return results

    def save_agent_run(
        self,
        correlation_id: str,
        symbol: str,
        agent_name: str,
        status: str,
        latency_ms: float,
        summary: str,
        payload: dict[str, Any],
    ) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO agent_runs (
                    correlation_id, symbol, agent_name, status, latency_ms, summary, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    correlation_id,
                    symbol,
                    agent_name,
                    status,
                    latency_ms,
                    summary,
                    json.dumps(payload),
                    utc_iso(),
                ),
            )

    def get_recent_agent_runs(self, limit: int = 60, symbol: str | None = None) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            if symbol:
                rows = conn.execute(
                    "SELECT * FROM agent_runs WHERE symbol = ? ORDER BY id DESC LIMIT ?",
                    (symbol, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM agent_runs ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["payload"] = json.loads(item.pop("payload_json", "{}"))
            except json.JSONDecodeError:
                item["payload"] = {}
            out.append(item)
        return out

    def record_ai_job(
        self,
        job_id: str,
        correlation_id: str,
        symbol: str,
        status: str,
        model_id: str,
        prompt_version: str,
        input_hash: str,
        output_hash: str = "",
        latency_ms: float = 0.0,
        action: str = "WAIT",
        thesis: str = "",
        error_message: str = "",
        completed_at: str = "",
    ) -> None:
        now = utc_iso()
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO ai_reasoning_jobs (
                    job_id, correlation_id, symbol, status, model_id, prompt_version,
                    input_hash, output_hash, latency_ms, action, thesis, error_message,
                    created_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status=excluded.status,
                    output_hash=excluded.output_hash,
                    latency_ms=excluded.latency_ms,
                    action=excluded.action,
                    thesis=excluded.thesis,
                    error_message=excluded.error_message,
                    completed_at=excluded.completed_at
                """,
                (
                    job_id,
                    correlation_id,
                    symbol,
                    status,
                    model_id,
                    prompt_version,
                    input_hash,
                    output_hash,
                    latency_ms,
                    action,
                    thesis,
                    error_message,
                    now,
                    completed_at,
                ),
            )

    def get_ai_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_reasoning_jobs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def count_ai_calls_last_hour(self) -> int:
        with self.db.session() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM ai_reasoning_jobs
                WHERE created_at >= strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')
                """
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def save_signal(self, signal: Signal) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO signals (
                    signal_id, correlation_id, symbol, action, direction, setup_type, timeframe,
                    entry_low, entry_high, entry_price, stop_loss, take_profit_json,
                    invalidation_reason, planned_rr, five_factor_score, confluence_score,
                    status, reasoning, chart_source, chart_data_timestamp_utc, data_age_seconds,
                    rejection_reasons_json, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    signal.signal_id,
                    signal.correlation_id,
                    signal.symbol,
                    signal.action.value,
                    signal.direction.value if signal.direction else None,
                    signal.setup_type.value,
                    signal.timeframe,
                    signal.entry_zone.low if signal.entry_zone else None,
                    signal.entry_zone.high if signal.entry_zone else None,
                    signal.entry_price,
                    signal.stop_loss,
                    json.dumps(signal.take_profit),
                    signal.invalidation_reason,
                    signal.planned_rr,
                    signal.five_factor_score,
                    signal.confluence_score,
                    signal.status.value,
                    signal.reasoning,
                    signal.chart_source,
                    signal.chart_data_timestamp_utc,
                    signal.data_age_seconds,
                    json.dumps(signal.rejection_reasons),
                    signal.model_dump_json(),
                    signal.created_at,
                ),
            )

    def update_signal_outcome(
        self,
        signal_id: str,
        new_status: str,
        hit_price: float,
        hit_level: str,
        closed_at: str,
        outcome_reason: str,
    ) -> dict[str, Any] | None:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT payload_json FROM signals WHERE signal_id = ?",
                (signal_id,),
            ).fetchone()
            if not row:
                return None
            try:
                payload = json.loads(row["payload_json"])
            except json.JSONDecodeError:
                payload = {"signal_id": signal_id}
            payload["status"] = new_status
            payload["hit_price"] = hit_price
            payload["hit_level"] = hit_level
            payload["closed_at"] = closed_at
            payload["outcome_reason"] = outcome_reason
            conn.execute(
                "UPDATE signals SET status = ?, payload_json = ? WHERE signal_id = ?",
                (new_status, json.dumps(payload), signal_id),
            )
            return payload

    def get_signals(self, limit: int = 100, status: str | None = None, symbol: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT payload_json FROM signals WHERE 1=1"
        params: list[Any] = []
        if status and status != "ALL":
            query += " AND status = ?"
            params.append(status)
        if symbol:
            query += " AND symbol = ?"
            params.append(symbol)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        with self.db.session() as conn:
            rows = conn.execute(query, params).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            try:
                results.append(json.loads(r["payload_json"]))
            except json.JSONDecodeError:
                continue
        return results

    def enqueue_telegram(self, message_id: str, event_type: str, symbol: str, chat_id: str, body: str, status: str) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO telegram_outbox (
                    message_id, event_type, symbol, chat_id, body_markdown, status, attempts, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (message_id, event_type, symbol, chat_id, body, status, utc_iso()),
            )

    def update_telegram_status(self, message_id: str, status: str, attempts: int, last_error: str = "", sent_at: str = "") -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                UPDATE telegram_outbox
                SET status = ?, attempts = ?, last_error = ?, sent_at = ?
                WHERE message_id = ?
                """,
                (status, attempts, last_error, sent_at, message_id),
            )

    def get_telegram_outbox(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM telegram_outbox ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_pipeline_run(
        self,
        cycle_id: str,
        trigger_source: str,
        status: str,
        symbols_scanned: int,
        signals_generated: int,
        no_trade_count: int,
        rejected_count: int,
        duration_ms: float,
        nodes: list[dict[str, Any]],
        started_at: str,
        completed_at: str = "",
    ) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO pipeline_runs (
                    cycle_id, trigger_source, status, symbols_scanned, signals_generated,
                    no_trade_count, rejected_count, duration_ms, nodes_json, started_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cycle_id) DO UPDATE SET
                    status=excluded.status,
                    symbols_scanned=excluded.symbols_scanned,
                    signals_generated=excluded.signals_generated,
                    no_trade_count=excluded.no_trade_count,
                    rejected_count=excluded.rejected_count,
                    duration_ms=excluded.duration_ms,
                    nodes_json=excluded.nodes_json,
                    completed_at=excluded.completed_at
                """,
                (
                    cycle_id,
                    trigger_source,
                    status,
                    symbols_scanned,
                    signals_generated,
                    no_trade_count,
                    rejected_count,
                    duration_ms,
                    json.dumps(nodes),
                    started_at,
                    completed_at,
                ),
            )

    def get_pipeline_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["nodes"] = json.loads(item.pop("nodes_json", "[]"))
            except json.JSONDecodeError:
                item["nodes"] = []
            out.append(item)
        return out

    def add_system_event(
        self,
        level: str,
        module: str,
        message: str,
        correlation_id: str = "",
        details: dict[str, Any] | None = None,
    ) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO system_events (level, module, correlation_id, message, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (level.upper(), module, correlation_id, message, json.dumps(details or {}), utc_iso()),
            )

    def get_system_events(self, limit: int = 100, level: str | None = None, module: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM system_events WHERE 1=1"
        params: list[Any] = []
        if level and level != "ALL":
            query += " AND level = ?"
            params.append(level.upper())
        if module and module != "ALL":
            query += " AND module = ?"
            params.append(module)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self.db.session() as conn:
            rows = conn.execute(query, params).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["details"] = json.loads(item.pop("details_json", "{}"))
            except json.JSONDecodeError:
                item["details"] = {}
            out.append(item)
        return out

    def get_state(self, key: str, default: str = "") -> str:
        with self.db.session() as conn:
            row = conn.execute("SELECT value FROM system_state WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_state(self, key: str, value: str) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (key, value, utc_iso()),
            )

    def get_kill_switch(self) -> bool:
        return self.get_state("kill_switch", "false").lower() == "true"

    def set_kill_switch(self, enabled: bool) -> None:
        self.set_state("kill_switch", "true" if enabled else "false")

    def get_selected_symbols(self, allowed_symbols: list[str]) -> list[str]:
        raw = self.get_state("selected_symbols", "")
        if raw == "":
            return list(allowed_symbols)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return list(allowed_symbols)
        if not isinstance(parsed, list):
            return list(allowed_symbols)
        selected_set = {str(x).upper() for x in parsed}
        return [sym for sym in allowed_symbols if sym in selected_set]

    def set_selected_symbols(self, symbols: list[str], allowed_symbols: list[str]) -> list[str]:
        allowed_set = set(allowed_symbols)
        requested_set = {str(s).upper() for s in symbols if str(s).upper() in allowed_set}
        normalized = [sym for sym in allowed_symbols if sym in requested_set]
        self.set_state("selected_symbols", json.dumps(normalized))
        return normalized

    # NEW: Manual Start Control
    def get_system_active(self) -> bool:
        """Get manual start control flag - system only runs when True."""
        return self.get_state("system_active", "false").lower() == "true"

    def set_system_active(self, active: bool) -> None:
        """Set manual start control flag."""
        self.set_state("system_active", "true" if active else "false")

    # NEW: Trade Learning System
    def save_trade_lesson(
        self,
        lesson_id: str,
        signal_id: str,
        symbol: str,
        setup_type: str,
        direction: str,
        entry_conditions: dict[str, Any],
        decision_rationale: str,
        outcome: str,
        outcome_price: float,
        outcome_timestamp: str,
        lesson_learned: str,
        lesson_category: str = "structure",
        importance_score: float = 1.0,
    ) -> None:
        """Save a learned lesson from a completed trade (SL or TP hit)."""
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO trade_lessons (
                    lesson_id, signal_id, symbol, setup_type, direction,
                    entry_conditions_json, decision_rationale, outcome,
                    outcome_price, outcome_timestamp, lesson_learned,
                    lesson_category, importance_score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lesson_id,
                    signal_id,
                    symbol,
                    setup_type,
                    direction,
                    json.dumps(entry_conditions),
                    decision_rationale,
                    outcome,
                    outcome_price,
                    outcome_timestamp,
                    lesson_learned,
                    lesson_category,
                    importance_score,
                    utc_iso(),
                ),
            )

    def get_recent_lessons(self, symbol: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve recent trade lessons for learning injection into AGY prompt."""
        with self.db.session() as conn:
            if symbol:
                rows = conn.execute(
                    """
                    SELECT lesson_id, symbol, setup_type, direction, outcome,
                           lesson_learned, lesson_category, importance_score, created_at
                    FROM trade_lessons
                    WHERE symbol = ?
                    ORDER BY importance_score DESC, created_at DESC
                    LIMIT ?
                    """,
                    (symbol, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT lesson_id, symbol, setup_type, direction, outcome,
                           lesson_learned, lesson_category, importance_score, created_at
                    FROM trade_lessons
                    ORDER BY importance_score DESC, created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    # NEW: Volume Profile Cache
    def save_volume_profile(
        self,
        symbol: str,
        timeframe: str,
        poc_price: float,
        vah_price: float,
        val_price: float,
        volume_nodes: list[dict[str, float]],
    ) -> None:
        """Cache Volume Profile data fetched from TradingView."""
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO volume_profile_cache (
                    symbol, timeframe, poc_price, vah_price, val_price,
                    volume_nodes_json, captured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    timeframe,
                    poc_price,
                    vah_price,
                    val_price,
                    json.dumps(volume_nodes),
                    utc_iso(),
                ),
            )

    def get_latest_volume_profile(self, symbol: str, timeframe: str) -> dict[str, Any] | None:
        """Retrieve most recent Volume Profile for a symbol/timeframe."""
        with self.db.session() as conn:
            row = conn.execute(
                """
                SELECT poc_price, vah_price, val_price, volume_nodes_json, captured_at
                FROM volume_profile_cache
                WHERE symbol = ? AND timeframe = ?
                ORDER BY captured_at DESC
                LIMIT 1
                """,
                (symbol, timeframe),
            ).fetchone()
        if row:
            result = dict(row)
            try:
                result["volume_nodes"] = json.loads(result.pop("volume_nodes_json", "[]"))
            except json.JSONDecodeError:
                result["volume_nodes"] = []
            return result
        return None
