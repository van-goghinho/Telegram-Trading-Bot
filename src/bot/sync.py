"""Position sync: compare exchange state with DB/portfolio state."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.bot.engine import TradingEngine

from src.storage.live_repository import delete_live_position

logger = logging.getLogger(__name__)


def sync_positions(engine: TradingEngine, auto_fix: bool = True) -> list[str]:
    """Compare exchange positions with portfolio state.

    Args:
        engine: TradingEngine instance
        auto_fix: If True, automatically clean up orphaned DB positions

    Returns a list of discrepancy descriptions (empty = all OK).
    """
    discrepancies: list[str] = []

    try:
        state = engine.exchange.info.user_state(engine.exchange.address)
    except Exception as e:
        logger.error("Position sync: failed to fetch exchange state: %s", e)
        return [f"FETCH_ERROR: {e}"]

    exchange_coins: dict[str, float] = {}
    for ap in state.get("assetPositions", []):
        coin = ap["position"]["coin"]
        szi = float(ap["position"]["szi"])
        if szi != 0:
            exchange_coins[coin] = szi

    db_coins: dict[str, int] = {}
    positions_to_remove = []
    
    for msg_id, pos in engine.portfolio.positions.items():
        coin = pos.pair.replace("USDT", "")
        db_coins[coin] = msg_id

        if coin not in exchange_coins:
            discrepancies.append(f"ORPHAN_DB: {pos.pair} in portfolio but not on exchange")
            
            if auto_fix:
                logger.warning("Auto-removing ORPHAN_DB: %s (msg %d)", pos.pair, msg_id)
                engine.portfolio.available_capital += pos.allocated_capital
                engine.portfolio.engaged_capital -= pos.allocated_capital
                delete_live_position(engine.db, msg_id)
                positions_to_remove.append(msg_id)
    
    for msg_id in positions_to_remove:
        pos = engine.portfolio.positions.pop(msg_id, None)
        if pos and pos.pair in engine.portfolio.pair_positions:
            del engine.portfolio.pair_positions[pos.pair]
    
    for coin in exchange_coins:
        if coin not in db_coins:
            discrepancies.append(
                f"ORPHAN_EXCHANGE: {coin} on exchange but not in portfolio (size: {exchange_coins[coin]})"
            )
            logger.warning(
                "ORPHAN_EXCHANGE detected: %s has open position (size: %s) but not in portfolio. "
                "This may indicate a missed signal or recovery needed.",
                coin, exchange_coins[coin]
            )

    return discrepancies
