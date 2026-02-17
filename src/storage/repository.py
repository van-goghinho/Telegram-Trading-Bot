"""SQLite CRUD operations for signals and updates."""

import json
import sqlite3
from typing import Optional

from src.models.signals import SLUpdate, TPUpdate, TradingSignal


def insert_signal(conn: sqlite3.Connection, signal: TradingSignal) -> None:
    """Insert a parsed signal into the database."""
    risk_emoji = None
    risk_level = None
    risk_reasons = None
    if signal.risk_level:
        risk_emoji = signal.risk_level.emoji
        risk_level = signal.risk_level.level
        risk_reasons = json.dumps(signal.risk_level.reasons)

    conn.execute(
        """INSERT OR IGNORE INTO signals
           (message_id, pair, timestamp, version, entry,
            target_1, target_2, target_3, target_4,
            stop_loss_1, stop_loss_2,
            volume_rank, volume_total_pairs, market_cap,
            risk_level_emoji, risk_level, risk_reasons,
            tradingview_url, is_new)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            signal.message_id,
            signal.pair,
            signal.timestamp.isoformat(),
            signal.version,
            float(signal.entry),
            float(signal.target_1),
            float(signal.target_2),
            float(signal.target_3),
            float(signal.target_4),
            float(signal.stop_loss_1),
            float(signal.stop_loss_2) if signal.stop_loss_2 else None,
            signal.volume_rank,
            signal.volume_total_pairs,
            signal.market_cap,
            risk_emoji,
            risk_level,
            risk_reasons,
            signal.tradingview_url,
            signal.is_new,
        ),
    )


def insert_tp_update(conn: sqlite3.Connection, update: TPUpdate) -> None:
    """Insert a TP update into the database."""
    conn.execute(
        """INSERT OR IGNORE INTO tp_updates
           (message_id, reply_to_message_id, timestamp, pair, targets_hit, target_prices)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            update.message_id,
            update.reply_to_message_id,
            update.timestamp.isoformat(),
            update.pair,
            json.dumps(update.targets_hit),
            json.dumps({str(k): str(v) for k, v in update.target_prices.items()}),
        ),
    )


def insert_sl_update(conn: sqlite3.Connection, update: SLUpdate) -> None:
    """Insert an SL update into the database."""
    conn.execute(
        """INSERT OR IGNORE INTO sl_updates
           (message_id, reply_to_message_id, timestamp, pair, stop_loss_number, stop_loss_price)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            update.message_id,
            update.reply_to_message_id,
            update.timestamp.isoformat(),
            update.pair,
            update.stop_loss_number,
            float(update.stop_loss_price),
        ),
    )


def insert_parse_error(
    conn: sqlite3.Connection,
    message_id: Optional[int],
    stage: str,
    error: str,
    text_preview: Optional[str] = None,
) -> None:
    """Insert a parsing error for tracking."""
    conn.execute(
        """INSERT INTO parse_errors (message_id, stage, error, text_preview)
           VALUES (?, ?, ?, ?)""",
        (message_id, stage, error, text_preview[:500] if text_preview else None),
    )
