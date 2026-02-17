"""CRUD operations for live trading state."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from src.backtest.position import Position, PositionClose
from src.bot.models import LiveOrder


def save_live_position(conn: sqlite3.Connection, pos: Position) -> None:
    """Insert or replace a live position in the database."""
    conn.execute(
        """INSERT OR REPLACE INTO live_positions
           (signal_message_id, pair, entry_price, targets, stop_loss,
            allocated_capital, open_timestamp, tp_exit_pcts,
            trading_fee_pct, leverage, remaining_pct, tps_hit, sl_hit,
            closes, entry_order_id, tp_order_ids, sl_order_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            pos.signal_message_id,
            pos.pair,
            pos.entry_price,
            json.dumps(pos.targets),
            pos.stop_loss,
            pos.allocated_capital,
            pos.open_timestamp.isoformat(),
            json.dumps(pos.tp_exit_pcts),
            pos.trading_fee_pct,
            pos.leverage,
            pos.remaining_pct,
            json.dumps(sorted(pos.tps_hit)),
            1 if pos.sl_hit else 0,
            json.dumps([
                {
                    "tp_level": c.tp_level,
                    "close_type": c.close_type,
                    "price": c.price,
                    "size_pct": c.size_pct,
                    "pnl": c.pnl,
                    "timestamp": c.timestamp.isoformat() if c.timestamp else None,
                }
                for c in pos.closes
            ]),
            pos.entry_order_id,
            json.dumps(pos.tp_order_ids),
            pos.sl_order_id,
        ),
    )
    conn.commit()


def update_live_position(conn: sqlite3.Connection, pos: Position) -> None:
    """Update an existing live position (same as save, uses INSERT OR REPLACE)."""
    save_live_position(conn, pos)


def delete_live_position(conn: sqlite3.Connection, signal_message_id: int) -> None:
    """Remove a closed position from the live positions table."""
    conn.execute(
        "DELETE FROM live_positions WHERE signal_message_id = ?",
        (signal_message_id,),
    )
    conn.commit()


def load_open_positions(conn: sqlite3.Connection) -> list[Position]:
    """Load all open positions from the database for recovery."""
    cursor = conn.execute("SELECT * FROM live_positions")
    columns = [desc[0] for desc in cursor.description]
    positions = []

    for row in cursor.fetchall():
        data = dict(zip(columns, row))
        pos = Position(
            signal_message_id=data["signal_message_id"],
            pair=data["pair"],
            entry_price=data["entry_price"],
            targets=json.loads(data["targets"]),
            stop_loss=data["stop_loss"],
            allocated_capital=data["allocated_capital"],
            open_timestamp=datetime.fromisoformat(data["open_timestamp"]),
            tp_exit_pcts=json.loads(data["tp_exit_pcts"]),
            trading_fee_pct=data["trading_fee_pct"],
            leverage=data["leverage"],
            remaining_pct=data["remaining_pct"],
            tps_hit=set(json.loads(data["tps_hit"])),
            sl_hit=bool(data["sl_hit"]),
            closes=[
                PositionClose(
                    tp_level=c["tp_level"],
                    close_type=c["close_type"],
                    price=c["price"],
                    size_pct=c["size_pct"],
                    pnl=c["pnl"],
                    timestamp=datetime.fromisoformat(c["timestamp"]) if c["timestamp"] else None,
                )
                for c in json.loads(data["closes"])
            ],
            entry_order_id=data["entry_order_id"],
            tp_order_ids={int(k): v for k, v in json.loads(data["tp_order_ids"]).items()},
            sl_order_id=data["sl_order_id"],
        )
        positions.append(pos)

    return positions


def save_live_order(
    conn: sqlite3.Connection,
    order: LiveOrder,
    signal_message_id: int | None = None,
) -> None:
    """Save an order to the audit log."""
    conn.execute(
        """INSERT INTO live_orders
           (order_id, pair, side, type, price, qty, status,
            filled_qty, avg_fill_price, signal_message_id, timestamp, raw)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            order.order_id,
            order.pair,
            order.side.value,
            order.type.value,
            order.price,
            order.qty,
            order.status.value,
            order.filled_qty,
            order.avg_fill_price,
            signal_message_id,
            order.timestamp.isoformat(),
            json.dumps(order.raw),
        ),
    )
    conn.commit()


def log_error(
    conn: sqlite3.Connection,
    context: str,
    error: str,
    details: str | None = None,
) -> None:
    """Log an error to the database."""
    conn.execute(
        "INSERT INTO live_errors (timestamp, context, error, details) VALUES (?, ?, ?, ?)",
        (datetime.now(timezone.utc).isoformat(), context, error, details),
    )
    conn.commit()
