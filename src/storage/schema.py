"""SQLite schema creation for parsed signals and backtest results."""

import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS signals (
    message_id INTEGER PRIMARY KEY,
    pair TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    version TEXT NOT NULL,
    entry REAL NOT NULL,
    target_1 REAL NOT NULL,
    target_2 REAL NOT NULL,
    target_3 REAL NOT NULL,
    target_4 REAL NOT NULL,
    stop_loss_1 REAL NOT NULL,
    stop_loss_2 REAL,
    volume_rank INTEGER,
    volume_total_pairs INTEGER,
    market_cap TEXT,
    risk_level_emoji TEXT,
    risk_level TEXT,
    risk_reasons TEXT,
    tradingview_url TEXT,
    is_new BOOLEAN DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_signals_pair ON signals(pair);
CREATE INDEX IF NOT EXISTS idx_signals_timestamp ON signals(timestamp);

CREATE TABLE IF NOT EXISTS tp_updates (
    message_id INTEGER PRIMARY KEY,
    reply_to_message_id INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    pair TEXT NOT NULL,
    targets_hit TEXT NOT NULL,
    target_prices TEXT NOT NULL,
    FOREIGN KEY (reply_to_message_id) REFERENCES signals(message_id)
);

CREATE INDEX IF NOT EXISTS idx_tp_reply ON tp_updates(reply_to_message_id);

CREATE TABLE IF NOT EXISTS sl_updates (
    message_id INTEGER PRIMARY KEY,
    reply_to_message_id INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    pair TEXT NOT NULL,
    stop_loss_number INTEGER NOT NULL,
    stop_loss_price REAL NOT NULL,
    FOREIGN KEY (reply_to_message_id) REFERENCES signals(message_id)
);

CREATE INDEX IF NOT EXISTS idx_sl_reply ON sl_updates(reply_to_message_id);

CREATE TABLE IF NOT EXISTS parse_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER,
    stage TEXT NOT NULL,
    error TEXT NOT NULL,
    text_preview TEXT
);
"""


def create_database(db_path: str | Path) -> sqlite3.Connection:
    """Create SQLite database with schema. Returns connection."""
    conn = sqlite3.connect(str(db_path))
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn
