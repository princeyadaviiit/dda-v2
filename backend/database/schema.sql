-- DDA Agent SQLite Schema (WAL mode, strict UTC ISO timestamps)

CREATE TABLE IF NOT EXISTS candles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    open_time TEXT NOT NULL,
    close_time TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    tick_volume REAL NOT NULL DEFAULT 0,
    is_closed INTEGER NOT NULL DEFAULT 1,
    provider_timestamp TEXT NOT NULL,
    received_at TEXT NOT NULL,
    source_tool TEXT NOT NULL,
    UNIQUE(symbol, timeframe, open_time)
);

CREATE INDEX IF NOT EXISTS idx_candles_sym_tf_time
    ON candles(symbol, timeframe, open_time DESC);

CREATE TABLE IF NOT EXISTS market_snapshots (
    symbol TEXT PRIMARY KEY,
    chart_symbol TEXT NOT NULL,
    exchange TEXT DEFAULT '',
    last_price REAL NOT NULL,
    bid REAL,
    ask REAL,
    spread_pips REAL,
    atr_14 REAL DEFAULT 0,
    rsi_14 REAL DEFAULT 50,
    macd_line REAL DEFAULT 0,
    macd_signal REAL DEFAULT 0,
    macd_hist REAL DEFAULT 0,
    h4_trend TEXT DEFAULT 'NEUTRAL',
    h1_trend TEXT DEFAULT 'NEUTRAL',
    m15_trend TEXT DEFAULT 'NEUTRAL',
    data_quality TEXT NOT NULL,
    data_age_seconds REAL DEFAULT 0,
    provider_timestamp TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    analysis_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    correlation_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    status TEXT NOT NULL,
    latency_ms REAL NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_sym_time
    ON agent_runs(symbol, created_at DESC);

CREATE TABLE IF NOT EXISTS ai_reasoning_jobs (
    job_id TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    status TEXT NOT NULL,
    model_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    output_hash TEXT DEFAULT '',
    latency_ms REAL DEFAULT 0,
    action TEXT DEFAULT 'WAIT',
    thesis TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_ai_jobs_created
    ON ai_reasoning_jobs(created_at DESC);

CREATE TABLE IF NOT EXISTS signals (
    signal_id TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    action TEXT NOT NULL,
    direction TEXT,
    setup_type TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    entry_low REAL,
    entry_high REAL,
    entry_price REAL,
    stop_loss REAL,
    take_profit_json TEXT NOT NULL DEFAULT '[]',
    invalidation_reason TEXT NOT NULL DEFAULT '',
    planned_rr REAL,
    five_factor_score INTEGER NOT NULL DEFAULT 0,
    confluence_score INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    reasoning TEXT NOT NULL DEFAULT '',
    chart_source TEXT NOT NULL DEFAULT 'TradingView MCP',
    chart_data_timestamp_utc TEXT NOT NULL,
    data_age_seconds REAL DEFAULT 0,
    rejection_reasons_json TEXT NOT NULL DEFAULT '[]',
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_signals_created
    ON signals(created_at DESC);

CREATE TABLE IF NOT EXISTS telegram_outbox (
    message_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    symbol TEXT DEFAULT '',
    chat_id TEXT DEFAULT '',
    body_markdown TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    sent_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    cycle_id TEXT PRIMARY KEY,
    trigger_source TEXT NOT NULL,
    status TEXT NOT NULL,
    symbols_scanned INTEGER NOT NULL DEFAULT 0,
    signals_generated INTEGER NOT NULL DEFAULT 0,
    no_trade_count INTEGER NOT NULL DEFAULT 0,
    rejected_count INTEGER NOT NULL DEFAULT 0,
    duration_ms REAL NOT NULL DEFAULT 0,
    nodes_json TEXT NOT NULL DEFAULT '[]',
    started_at TEXT NOT NULL,
    completed_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS system_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    module TEXT NOT NULL,
    correlation_id TEXT DEFAULT '',
    message TEXT NOT NULL,
    details_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_system_events_created
    ON system_events(created_at DESC);

CREATE TABLE IF NOT EXISTS system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Trade Learning System: stores lessons from past SL/TP outcomes
CREATE TABLE IF NOT EXISTS trade_lessons (
    lesson_id TEXT PRIMARY KEY,
    signal_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    setup_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_conditions_json TEXT NOT NULL,
    decision_rationale TEXT NOT NULL,
    outcome TEXT NOT NULL,
    outcome_price REAL NOT NULL,
    outcome_timestamp TEXT NOT NULL,
    lesson_learned TEXT NOT NULL,
    lesson_category TEXT NOT NULL DEFAULT 'structure',
    importance_score REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_trade_lessons_symbol
    ON trade_lessons(symbol, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_trade_lessons_category
    ON trade_lessons(lesson_category, created_at DESC);

-- Volume Profile data cache
CREATE TABLE IF NOT EXISTS volume_profile_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    poc_price REAL NOT NULL,
    vah_price REAL NOT NULL,
    val_price REAL NOT NULL,
    volume_nodes_json TEXT NOT NULL DEFAULT '[]',
    captured_at TEXT NOT NULL,
    UNIQUE(symbol, timeframe, captured_at)
);

CREATE INDEX IF NOT EXISTS idx_vp_cache_symbol
    ON volume_profile_cache(symbol, timeframe, captured_at DESC);
