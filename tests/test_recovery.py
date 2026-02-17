"""Tests for state recovery from database."""

from datetime import datetime, timezone

import pytest

from src.backtest.portfolio import Portfolio
from src.backtest.position import Position
from src.bot.config import LiveConfig
from src.bot.recovery import recover_state
from src.storage.live_repository import save_live_position
from src.storage.live_schema import create_live_database


@pytest.fixture
def db():
    return create_live_database(":memory:")


@pytest.fixture
def config():
    return LiveConfig(initial_capital=1000, allocation_pct=8.0, max_open_positions=10)


def _make_position(msg_id: int, pair: str, alloc: float = 80.0) -> Position:
    return Position(
        signal_message_id=msg_id,
        pair=pair,
        entry_price=100.0,
        targets=[105.0, 110.0, 115.0, 120.0],
        stop_loss=95.0,
        allocated_capital=alloc,
        open_timestamp=datetime(2025, 1, 15, tzinfo=timezone.utc),
        tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
        trading_fee_pct=0.06,
        leverage=2,
        entry_order_id="entry_1",
        tp_order_ids={1: "tp1", 2: "tp2", 3: "tp3", 4: "tp4"},
        sl_order_id="sl_1",
    )


class TestRecovery:
    def test_no_positions(self, db, config):
        portfolio = Portfolio(config=config)
        count = recover_state(portfolio, db)
        assert count == 0
        assert len(portfolio.positions) == 0

    def test_recover_single_position(self, db, config):
        pos = _make_position(1, "BTCUSDT")
        save_live_position(db, pos)

        portfolio = Portfolio(config=config)
        count = recover_state(portfolio, db)

        assert count == 1
        assert 1 in portfolio.positions
        assert portfolio.positions[1].pair == "BTCUSDT"
        assert portfolio.available_capital == 1000 - 80
        assert portfolio.engaged_capital == 80

    def test_recover_multiple_positions(self, db, config):
        save_live_position(db, _make_position(1, "BTCUSDT", alloc=80))
        save_live_position(db, _make_position(2, "ETHUSDT", alloc=80))

        portfolio = Portfolio(config=config)
        count = recover_state(portfolio, db)

        assert count == 2
        assert len(portfolio.positions) == 2
        assert "BTCUSDT" in portfolio.pair_positions
        assert "ETHUSDT" in portfolio.pair_positions
        assert portfolio.available_capital == 1000 - 160
        assert portfolio.engaged_capital == 160

    def test_recover_preserves_order_ids(self, db, config):
        pos = _make_position(1, "BTCUSDT")
        save_live_position(db, pos)

        portfolio = Portfolio(config=config)
        recover_state(portfolio, db)

        recovered = portfolio.positions[1]
        assert recovered.entry_order_id == "entry_1"
        assert recovered.tp_order_ids == {1: "tp1", 2: "tp2", 3: "tp3", 4: "tp4"}
        assert recovered.sl_order_id == "sl_1"

    def test_recover_partial_tp(self, db, config):
        pos = _make_position(1, "BTCUSDT")
        pos.apply_tp(1, datetime(2025, 1, 16, tzinfo=timezone.utc))
        save_live_position(db, pos)

        portfolio = Portfolio(config=config)
        recover_state(portfolio, db)

        recovered = portfolio.positions[1]
        assert 1 in recovered.tps_hit
        assert recovered.remaining_pct == 75.0
        assert len(recovered.closes) == 1
