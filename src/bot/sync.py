"""Position sync: compare exchange state with DB/portfolio state."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.bot.engine import TradingEngine

logger = logging.getLogger(__name__)


def sync_positions(engine: TradingEngine) -> list[str]:
    """Compare exchange positions with portfolio state.

    Returns a list of discrepancy descriptions (empty = all OK).
    Detection only — does not auto-correct.
    """
    discrepancies: list[str] = []

    # 1. Fetch exchange positions
    try:
        state = engine.exchange.info.user_state(engine.exchange.address)
    except Exception as e:
        logger.error("Position sync: failed to fetch exchange state: %s", e)
        return [f"FETCH_ERROR: {e}"]

    exchange_coins: set[str] = set()
    for ap in state.get("assetPositions", []):
        coin = ap["position"]["coin"]
        szi = float(ap["position"]["szi"])
        if szi != 0:
            exchange_coins.add(coin)

    # 2. Get portfolio positions
    db_coins: set[str] = set()
    for pos in engine.portfolio.positions.values():
        coin = pos.pair.replace("USDT", "")
        db_coins.add(coin)

        if coin not in exchange_coins:
            discrepancies.append(
                f"ORPHAN_DB: {pos.pair} in portfolio but not on exchange"
            )

    # 3. Check for exchange positions not in portfolio
    for coin in exchange_coins:
        if coin not in db_coins:
            discrepancies.append(
                f"ORPHAN_EXCHANGE: {coin} on exchange but not in portfolio"
            )

    return discrepancies
