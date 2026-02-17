"""Tests for DryRunExchangeClient."""

from unittest.mock import MagicMock, patch

import pytest

from src.bot.exchange import DryRunExchangeClient
from src.bot.models import OrderSide, OrderStatus, OrderType


MOCK_META = {
    "universe": [
        {"name": "BTC", "szDecimals": 5, "maxLeverage": 50},
        {"name": "ETH", "szDecimals": 4, "maxLeverage": 50},
    ]
}


@pytest.fixture
def mock_hl():
    with (
        patch("src.bot.exchange.Exchange") as mock_exchange_cls,
        patch("src.bot.exchange.Info") as mock_info_cls,
        patch("src.bot.exchange.eth_account") as mock_eth,
    ):
        mock_info = MagicMock()
        mock_info.meta.return_value = MOCK_META
        mock_info.all_mids.return_value = {"BTC": "50000.0", "ETH": "2000.0"}
        mock_info.user_state.return_value = {
            "marginSummary": {"accountValue": "1000", "totalMarginUsed": "0"}
        }
        mock_info_cls.return_value = mock_info

        mock_exchange = MagicMock()
        mock_exchange_cls.return_value = mock_exchange

        mock_eth.Account.from_key.return_value = MagicMock()

        yield {"exchange": mock_exchange, "info": mock_info}


@pytest.fixture
def dry_client(mock_hl):
    return DryRunExchangeClient("0xkey", "0xaddr", testnet=True)


class TestDryRunExchangeClient:
    def test_market_order_no_real_call(self, dry_client, mock_hl):
        order = dry_client.place_market_order("BTCUSDT", OrderSide.BUY, 100.0)
        assert order.status == OrderStatus.FILLED
        assert order.filled_qty > 0
        assert order.avg_fill_price == 50000.0
        assert order.raw == {"dry_run": True}
        # Real exchange.market_open should NOT be called
        mock_hl["exchange"].market_open.assert_not_called()

    def test_limit_order_no_real_call(self, dry_client, mock_hl):
        order = dry_client.place_limit_order("ETHUSDT", OrderSide.SELL, 2500.0, 0.1)
        assert order.status == OrderStatus.OPEN
        assert order.price == 2500.0
        assert order.raw == {"dry_run": True}
        mock_hl["exchange"].order.assert_not_called()

    def test_stop_order_no_real_call(self, dry_client, mock_hl):
        order = dry_client.place_stop_order("BTCUSDT", OrderSide.SELL, 48000.0, 0.002)
        assert order.status == OrderStatus.OPEN
        assert order.price == 48000.0
        mock_hl["exchange"].order.assert_not_called()

    def test_cancel_returns_true(self, dry_client, mock_hl):
        assert dry_client.cancel_order("BTCUSDT", "123") is True
        mock_hl["exchange"].cancel.assert_not_called()

    def test_sequential_oids(self, dry_client):
        o1 = dry_client.place_limit_order("BTCUSDT", OrderSide.SELL, 55000.0, 0.001)
        o2 = dry_client.place_limit_order("ETHUSDT", OrderSide.SELL, 2500.0, 0.01)
        assert int(o2.order_id) == int(o1.order_id) + 1

    def test_get_order_status_returns_filled(self, dry_client):
        order = dry_client.get_order_status("BTCUSDT", "999")
        assert order.status == OrderStatus.FILLED

    def test_close_position_no_real_call(self, dry_client, mock_hl):
        order = dry_client.close_position_market("BTCUSDT")
        assert order.status == OrderStatus.FILLED
        mock_hl["exchange"].market_close.assert_not_called()

    def test_get_balance_uses_real_exchange(self, dry_client, mock_hl):
        """DryRun still reads real balance from exchange."""
        balance = dry_client.get_balance()
        assert balance["total"] == 1000.0
        mock_hl["info"].user_state.assert_called()
