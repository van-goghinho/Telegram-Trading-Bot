"""State recovery from database on bot restart."""

from __future__ import annotations

import logging
import sqlite3

from src.backtest.portfolio import Portfolio
from src.bot.exchange import ExchangeClient
from src.storage.live_repository import delete_live_position, load_open_positions

logger = logging.getLogger(__name__)


def recover_state(
    portfolio: Portfolio,
    db: sqlite3.Connection,
    exchange: ExchangeClient | None = None,
) -> int:
    """Recover portfolio state from the live_positions database.

    Loads all open positions, reconstructs portfolio capital allocation,
    verifies orders on exchange, and cleans up orphaned positions.

    Returns the number of recovered positions.
    """
    positions = load_open_positions(db)

    if not positions:
        logger.info("No positions to recover")
        return 0

    if exchange:
        positions = _verify_and_clean_positions(positions, db, exchange)

    valid_count = 0
    for pos in positions:
        portfolio.available_capital -= pos.allocated_capital
        portfolio.engaged_capital += pos.allocated_capital
        portfolio.positions[pos.signal_message_id] = pos
        portfolio.pair_positions[pos.pair] = pos.signal_message_id
        portfolio.signals_opened += 1

        logger.info(
            "Recovered position: %s (msg %d), alloc=$%.2f, remaining=%.1f%%",
            pos.pair, pos.signal_message_id, pos.allocated_capital, pos.remaining_pct,
        )
        valid_count += 1

    logger.info("Recovered %d positions, available=$%.2f", valid_count, portfolio.available_capital)
    return valid_count


def _verify_and_clean_positions(positions, db: sqlite3.Connection, exchange: ExchangeClient) -> list:
    """Verify positions against exchange and clean up orphans.
    
    Returns only valid positions that still exist on exchange.
    """
    valid_positions = []
    
    try:
        state = exchange.info.user_state(exchange.address)
    except Exception as e:
        logger.warning("Could not fetch exchange state: %s", e)
        return positions
    
    exchange_coins = {}
    for ap in state.get("assetPositions", []):
        coin = ap["position"]["coin"]
        szi = float(ap["position"]["szi"])
        if szi != 0:
            exchange_coins[coin] = szi
    
    for pos in positions:
        coin = pos.pair.replace("USDT", "")
        
        if coin not in exchange_coins:
            logger.warning(
                "ORPHAN_DB: %s (msg %d) in DB but not on exchange - removing",
                pos.pair, pos.signal_message_id
            )
            delete_live_position(db, pos.signal_message_id)
            continue
        
        logger.info(
            "Verified position: %s still on exchange (size: %s)",
            coin, exchange_coins[coin]
        )
        valid_positions.append(pos)
    
    return valid_positions


def cleanup_orphaned_db_positions(
    portfolio: Portfolio,
    db: sqlite3.Connection,
    exchange: ExchangeClient,
) -> list[str]:
    """Clean up positions that are in DB but no longer on exchange.
    
    Returns list of cleaned up position descriptions.
    """
    cleaned = []
    
    try:
        state = exchange.info.user_state(exchange.address)
    except Exception as e:
        logger.error("Could not fetch exchange state: %s", e)
        return [f"FETCH_ERROR: {e}"]
    
    exchange_coins = set()
    for ap in state.get("assetPositions", []):
        coin = ap["position"]["coin"]
        szi = float(ap["position"]["szi"])
        if szi != 0:
            exchange_coins.add(coin)
    
    for msg_id, pos in list(portfolio.positions.items()):
        coin = pos.pair.replace("USDT", "")
        
        if coin not in exchange_coins:
            logger.warning(
                "Auto-cleanup ORPHAN_DB: %s (msg %d) - position closed on exchange",
                pos.pair, msg_id
            )
            
            portfolio.available_capital += pos.allocated_capital
            portfolio.engaged_capital -= pos.allocated_capital
            del portfolio.positions[msg_id]
            if pos.pair in portfolio.pair_positions:
                del portfolio.pair_positions[pos.pair]
            
            delete_live_position(db, msg_id)
            cleaned.append(f"ORPHAN_DB: {pos.pair}")
    
    return cleaned
