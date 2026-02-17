"""Tests for the TradingEngine."""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.backtest.portfolio import Portfolio
from src.bot.config import LiveConfig
from src.bot.engine import TradingEngine
from src.bot.models import LiveOrder, OrderSide, OrderStatus, OrderType
from src.models.signals import SLUpdate, TPUpdate, TradingSignal
from src.storage.live_schema import create_live_database


def _make_config() -> LiveConfig:
    return LiveConfig(
        initial_capital=1000,
        allocation_pct=8.0,
        max_open_positions=10,
        leverage=2,
        trading_fee_pct=0.06,
        tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
    )


def _make_signal(msg_id: int = 1, pair: str = "BTCUSDT") -> TradingSignal:
    return TradingSignal(
        message_id=msg_id,
        pair=pair,
        timestamp=datetime(2025, 1, 15, tzinfo=timezone.utc),
        version="v1",
        entry=Decimal("50000"),
        target_1=Decimal("51000"),
        target_2=Decimal("52000"),
        target_3=Decimal("53000"),
        target_4=Decimal("54000"),
        stop_loss_1=Decimal("49000"),
    )


def _make_fill_order(order_id: str = "ord1", qty: float = 0.0032) -> LiveOrder:
    return LiveOrder(
        order_id=order_id,
        pair="BTCUSDT",
        side=OrderSide.BUY,
        type=OrderType.MARKET,
        price=50000.0,
        qty=qty,
        status=OrderStatus.FILLED,
        filled_qty=qty,
        avg_fill_price=50000.0,
    )


@pytest.fixture
def engine():
    config = _make_config()
    portfolio = Portfolio(config=config)
    exchange = MagicMock()
    alerter = MagicMock()
    alerter.alert_position_opened = AsyncMock()
    alerter.alert_tp_hit = AsyncMock()
    alerter.alert_sl_hit = AsyncMock()
    alerter.alert_abandoned = AsyncMock()
    alerter.alert_error = AsyncMock()
    alerter.alert_daily_summary = AsyncMock()
    db = create_live_database(":memory:")

    eng = TradingEngine(
        config=config,
        portfolio=portfolio,
        exchange=exchange,
        alerter=alerter,
        db=db,
    )
    return eng


class TestOnSignal:
    @pytest.mark.asyncio
    async def test_signal_opens_position(self, engine):
        engine.exchange.place_market_order.return_value = _make_fill_order()
        engine.exchange.place_limit_order.return_value = LiveOrder(
            order_id="tp_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.LIMIT, price=51000.0, qty=0.0008,
            status=OrderStatus.OPEN,
        )
        engine.exchange.place_stop_order.return_value = LiveOrder(
            order_id="sl_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.STOP, price=49000.0, qty=0.0032,
            status=OrderStatus.OPEN,
        )

        signal = _make_signal()
        await engine.on_signal(signal)

        assert len(engine.portfolio.positions) == 1
        assert signal.message_id in engine.portfolio.positions
        pos = engine.portfolio.positions[signal.message_id]
        assert pos.pair == "BTCUSDT"
        assert pos.entry_order_id == "ord1"
        engine.alerter.alert_position_opened.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_duplicate_pair_rejected(self, engine):
        engine.exchange.place_market_order.return_value = _make_fill_order()
        engine.exchange.place_limit_order.return_value = LiveOrder(
            order_id="tp", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.LIMIT, price=51000.0, qty=0.001,
            status=OrderStatus.OPEN,
        )
        engine.exchange.place_stop_order.return_value = LiveOrder(
            order_id="sl", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.STOP, price=49000.0, qty=0.001,
            status=OrderStatus.OPEN,
        )

        await engine.on_signal(_make_signal(msg_id=1))
        await engine.on_signal(_make_signal(msg_id=2))  # Duplicate

        assert len(engine.portfolio.positions) == 1
        assert engine.portfolio.signals_ignored_duplicate == 1

    @pytest.mark.asyncio
    async def test_failed_entry_order(self, engine):
        engine.exchange.place_market_order.return_value = LiveOrder(
            order_id="", pair="BTCUSDT", side=OrderSide.BUY,
            type=OrderType.MARKET, price=None, qty=0.0,
            status=OrderStatus.FAILED,
        )

        await engine.on_signal(_make_signal())
        assert len(engine.portfolio.positions) == 0
        engine.alerter.alert_error.assert_awaited_once()


class TestOnTPUpdate:
    @pytest.mark.asyncio
    async def test_tp_hit(self, engine):
        # First open a position
        engine.exchange.place_market_order.return_value = _make_fill_order()
        engine.exchange.place_limit_order.return_value = LiveOrder(
            order_id="tp_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.LIMIT, price=51000.0, qty=0.0008,
            status=OrderStatus.OPEN,
        )
        engine.exchange.place_stop_order.return_value = LiveOrder(
            order_id="sl_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.STOP, price=49000.0, qty=0.0032,
            status=OrderStatus.OPEN,
        )
        await engine.on_signal(_make_signal(msg_id=1))

        # Mock order status check
        engine.exchange.get_order_status.return_value = LiveOrder(
            order_id="tp_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.LIMIT, price=51000.0, qty=0.0008,
            status=OrderStatus.FILLED, filled_qty=0.0032,
        )

        update = TPUpdate(
            message_id=10,
            reply_to_message_id=1,
            timestamp=datetime(2025, 1, 16, tzinfo=timezone.utc),
            pair="BTCUSDT",
            targets_hit=[1],
            target_prices={1: Decimal("51000")},
        )
        await engine.on_tp_update(update)

        pos = engine.portfolio.positions.get(1)
        assert pos is not None  # Still open (TP1 = 25%)
        assert 1 in pos.tps_hit
        engine.alerter.alert_tp_hit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_tp_orphan_ignored(self, engine):
        update = TPUpdate(
            message_id=10,
            reply_to_message_id=999,  # Unknown signal
            timestamp=datetime(2025, 1, 16, tzinfo=timezone.utc),
            pair="BTCUSDT",
            targets_hit=[1],
            target_prices={1: Decimal("51000")},
        )
        await engine.on_tp_update(update)
        engine.alerter.alert_tp_hit.assert_not_awaited()


class TestOnSLUpdate:
    @pytest.mark.asyncio
    async def test_sl_hit_closes_position(self, engine):
        # Open position
        engine.exchange.place_market_order.return_value = _make_fill_order()
        engine.exchange.place_limit_order.return_value = LiveOrder(
            order_id="tp_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.LIMIT, price=51000.0, qty=0.0008,
            status=OrderStatus.OPEN,
        )
        engine.exchange.place_stop_order.return_value = LiveOrder(
            order_id="sl_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.STOP, price=49000.0, qty=0.0032,
            status=OrderStatus.OPEN,
        )
        await engine.on_signal(_make_signal(msg_id=1))

        # Mock SL order filled
        engine.exchange.get_order_status.return_value = LiveOrder(
            order_id="sl_ord", pair="BTCUSDT", side=OrderSide.SELL,
            type=OrderType.STOP, price=49000.0, qty=0.0032,
            status=OrderStatus.FILLED,
        )

        update = SLUpdate(
            message_id=20,
            reply_to_message_id=1,
            timestamp=datetime(2025, 1, 16, tzinfo=timezone.utc),
            pair="BTCUSDT",
            stop_loss_number=1,
            stop_loss_price=Decimal("49000"),
        )
        await engine.on_sl_update(update)

        assert 1 not in engine.portfolio.positions  # Closed
        assert len(engine.portfolio.closed_positions) == 1
        engine.alerter.alert_sl_hit.assert_awaited_once()


class TestAbandonedCheck:
    @pytest.mark.asyncio
    async def test_old_position_abandoned(self, engine):
        # Manually inject an old position
        from src.backtest.position import Position
        old_pos = Position(
            signal_message_id=1,
            pair="BTCUSDT",
            entry_price=50000,
            targets=[51000, 52000, 53000, 54000],
            stop_loss=49000,
            allocated_capital=80,
            open_timestamp=datetime(2024, 12, 1, tzinfo=timezone.utc),
            tp_exit_pcts=[25, 25, 25, 25],
            trading_fee_pct=0.06,
            leverage=2,
            sl_order_id="sl1",
        )
        engine.portfolio.positions[1] = old_pos
        engine.portfolio.pair_positions["BTCUSDT"] = 1
        engine.portfolio.available_capital -= 80
        engine.portfolio.engaged_capital += 80

        engine.exchange.close_position_market.return_value = _make_fill_order()

        await engine.check_abandoned_positions()

        assert 1 not in engine.portfolio.positions
        engine.alerter.alert_abandoned.assert_awaited_once()
