"""SQLite schema for live trading state and audit logs."""

import sqlite3
from pathlib import Path

LIVE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS live_positions (
    signal_message_id INTEGER PRIMARY KEY,
    pair TEXT NOT NULL,
    entry_price REAL NOT NULL,
    targets TEXT NOT NULL,
    stop_loss REAL NOT NULL,
    allocated_capital REAL NOT NULL,
    open_timestamp TEXT NOT NULL,
    tp_exit_pcts TEXT NOT NULL,
    trading_fee_pct REAL NOT NULL DEFAULT 0.06,
    leverage INTEGER NOT NULL DEFAULT 2,
    remaining_pct REAL NOT NULL DEFAULT 100.0,
    tps_hit TEXT NOT NULL DEFAULT '[]',
    sl_hit INTEGER NOT NULL DEFAULT 0,
    closes TEXT NOT NULL DEFAULT '[]',
    entry_order_id TEXT,
    tp_order_ids TEXT NOT NULL DEFAULT '{}',
    sl_order_id TEXT
);

CREATE TABLE IF NOT EXISTS live_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    pair TEXT NOT NULL,
    side TEXT NOT NULL,
    type TEXT NOT NULL,
    price REAL,
    qty REAL NOT NULL,
    status TEXT NOT NULL,
    filled_qty REAL DEFAULT 0.0,
    avg_fill_price REAL DEFAULT 0.0,
    signal_message_id INTEGER,
    timestamp TEXT NOT NULL,
    raw TEXT
);

CREATE INDEX IF NOT EXISTS idx_live_orders_pair ON live_orders(pair);
CREATE INDEX IF NOT EXISTS idx_live_orders_signal ON live_orders(signal_message_id);

CREATE TABLE IF NOT EXISTS live_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    context TEXT NOT NULL,
    error TEXT NOT NULL,
    details TEXT
);
"""


def create_live_database(db_path: str | Path) -> sqlite3.Connection:
    """Create SQLite database with live trading schema. Returns connection."""
    conn = sqlite3.connect(str(db_path))
    conn.executescript(LIVE_SCHEMA_SQL)
    conn.commit()
    return conn
