"""Tests for position sync."""

from unittest.mock import MagicMock

import pytest

from src.bot.sync import sync_positions


def _make_engine(portfolio_pairs: list[str], exchange_coins: list[str]) -> MagicMock:
    """Create a mock engine with given portfolio pairs and exchange positions."""
    engine = MagicMock()

    # Portfolio positions
    positions = {}
    for i, pair in enumerate(portfolio_pairs):
        pos = MagicMock()
        pos.pair = pair
        positions[i] = pos
    engine.portfolio.positions = positions

    # Exchange state
    asset_positions = []
    for coin in exchange_coins:
        asset_positions.append({
            "position": {"coin": coin, "szi": "1.0", "entryPx": "100.0"}
        })
    engine.exchange.info.user_state.return_value = {
        "assetPositions": asset_positions,
    }
    engine.exchange.address = "0xaddr"

    return engine


class TestSyncPositions:
    def test_matching_state(self):
        engine = _make_engine(["BTCUSDT", "ETHUSDT"], ["BTC", "ETH"])
        discrepancies = sync_positions(engine)
        assert discrepancies == []

    def test_orphan_db(self):
        engine = _make_engine(["BTCUSDT", "ETHUSDT"], ["BTC"])
        discrepancies = sync_positions(engine)
        assert len(discrepancies) == 1
        assert "ORPHAN_DB" in discrepancies[0]
        assert "ETHUSDT" in discrepancies[0]

    def test_orphan_exchange(self):
        engine = _make_engine(["BTCUSDT"], ["BTC", "SOL"])
        discrepancies = sync_positions(engine)
        assert len(discrepancies) == 1
        assert "ORPHAN_EXCHANGE" in discrepancies[0]
        assert "SOL" in discrepancies[0]

    def test_both_orphans(self):
        engine = _make_engine(["ETHUSDT"], ["BTC"])
        discrepancies = sync_positions(engine)
        assert len(discrepancies) == 2

    def test_empty_both(self):
        engine = _make_engine([], [])
        discrepancies = sync_positions(engine)
        assert discrepancies == []

    def test_fetch_error(self):
        engine = MagicMock()
        engine.exchange.info.user_state.side_effect = Exception("timeout")
        engine.exchange.address = "0xaddr"
        discrepancies = sync_positions(engine)
        assert len(discrepancies) == 1
        assert "FETCH_ERROR" in discrepancies[0]
