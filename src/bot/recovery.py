"""State recovery from database on bot restart."""

from __future__ import annotations

import logging
import sqlite3

from src.backtest.portfolio import Portfolio
from src.bot.exchange import ExchangeClient
from src.storage.live_repository import load_open_positions

logger = logging.getLogger(__name__)


def recover_state(
    portfolio: Portfolio,
    db: sqlite3.Connection,
    exchange: ExchangeClient | None = None,
) -> int:
    """Recover portfolio state from the live_positions database.

    Loads all open positions, reconstructs portfolio capital allocation,
    and optionally verifies orders still exist on the exchange.

    Returns the number of recovered positions.
    """
    positions = load_open_positions(db)

    if not positions:
        logger.info("No positions to recover")
        return 0

    for pos in positions:
        # Re-engage capital
        portfolio.available_capital -= pos.allocated_capital
        portfolio.engaged_capital += pos.allocated_capital
        portfolio.positions[pos.signal_message_id] = pos
        portfolio.pair_positions[pos.pair] = pos.signal_message_id
        portfolio.signals_opened += 1

        logger.info(
            "Recovered position: %s (msg %d), alloc=$%.2f, remaining=%.1f%%",
            pos.pair, pos.signal_message_id, pos.allocated_capital, pos.remaining_pct,
        )

    # Verify orders on exchange if client available
    if exchange:
        for pos in positions:
            _verify_orders(pos, exchange)

    logger.info("Recovered %d positions, available=$%.2f", len(positions), portfolio.available_capital)
    return len(positions)


def _verify_orders(pos, exchange: ExchangeClient) -> None:
    """Check that position orders still exist on the exchange."""
    # Check TP orders
    for tp_level, order_id in list(pos.tp_order_ids.items()):
        if tp_level in pos.tps_hit:
            continue
        try:
            status = exchange.get_order_status(pos.pair, order_id)
            logger.debug("TP%d order %s: %s", tp_level, order_id, status.status.value)
        except Exception as e:
            logger.warning("Could not verify TP%d order %s: %s", tp_level, order_id, e)

    # Check SL order
    if pos.sl_order_id and not pos.sl_hit:
        try:
            status = exchange.get_order_status(pos.pair, pos.sl_order_id)
            logger.debug("SL order %s: %s", pos.sl_order_id, status.status.value)
        except Exception as e:
            logger.warning("Could not verify SL order %s: %s", pos.sl_order_id, e)
