"""Tests for ExchangeClient with mocked Hyperliquid SDK."""

from unittest.mock import MagicMock, patch

import pytest

from src.bot.exchange import ExchangeClient, _extract_oid, _extract_fill
from src.bot.models import OrderSide, OrderStatus, OrderType


# --- Mock meta response ---
MOCK_META = {
    "universe": [
        {"name": "BTC", "szDecimals": 5, "maxLeverage": 50},
        {"name": "ETH", "szDecimals": 4, "maxLeverage": 50},
        {"name": "SOL", "szDecimals": 2, "maxLeverage": 20},
    ]
}


@pytest.fixture
def mock_hl():
    """Create mocked Hyperliquid Exchange + Info."""
    with (
        patch("src.bot.exchange.Exchange") as mock_exchange_cls,
        patch("src.bot.exchange.Info") as mock_info_cls,
        patch("src.bot.exchange.eth_account") as mock_eth,
    ):
        mock_info = MagicMock()
        mock_info.meta.return_value = MOCK_META
        mock_info_cls.return_value = mock_info

        mock_exchange = MagicMock()
        mock_exchange_cls.return_value = mock_exchange

        mock_wallet = MagicMock()
        mock_eth.Account.from_key.return_value = mock_wallet

        yield {
            "exchange": mock_exchange,
            "info": mock_info,
            "wallet": mock_wallet,
        }


@pytest.fixture
def client(mock_hl):
    """Create an ExchangeClient with mocked HL SDK."""
    return ExchangeClient("0xkey", "0xaddr", testnet=True)


class TestExtractOid:
    def test_resting(self):
        result = {"response": {"data": {"statuses": [{"resting": {"oid": 123}}]}}}
        assert _extract_oid(result) == 123

    def test_filled(self):
        result = {"response": {"data": {"statuses": [
            {"filled": {"oid": 456, "totalSz": "0.01", "avgPx": "50000"}}
        ]}}}
        assert _extract_oid(result) == 456

    def test_error(self):
        result = {"response": {"data": {"statuses": [
            {"error": "Order must have minimum value of $10."}
        ]}}}
        with pytest.raises(RuntimeError, match="minimum value"):
            _extract_oid(result)


class TestExtractFill:
    def test_filled(self):
        result = {"response": {"data": {"statuses": [
            {"filled": {"oid": 1, "totalSz": "0.05", "avgPx": "1900.5"}}
        ]}}}
        fill = _extract_fill(result)
        assert fill["avg_px"] == 1900.5
        assert fill["total_sz"] == 0.05

    def test_resting(self):
        result = {"response": {"data": {"statuses": [{"resting": {"oid": 1}}]}}}
        assert _extract_fill(result) == {}


class TestExchangeClient:
    def test_init(self, mock_hl, client):
        mock_hl["info"].meta.assert_called_once()
        assert "BTC" in client._available_pairs
        assert "ETH" in client._available_pairs
        assert client._sz_decimals["BTC"] == 5

    def test_format_pair(self, client):
        assert client._format_pair("BTCUSDT") == "BTC"
        assert client._format_pair("ETHUSDT") == "ETH"
        assert client._format_pair("SOLUSDT") == "SOL"

    def test_round_qty(self, client):
        # BTC has 5 decimals
        assert client._round_qty("BTC", 0.123456789) == 0.12345
        # SOL has 2 decimals
        assert client._round_qty("SOL", 1.999) == 1.99

    def test_get_balance(self, client, mock_hl):
        mock_hl["info"].user_state.return_value = {
            "marginSummary": {
                "accountValue": "1200.50",
                "totalMarginUsed": "200.00",
            }
        }
        balance = client.get_balance()
        assert balance["total"] == 1200.50
        assert balance["used"] == 200.00
        assert balance["free"] == 1000.50

    def test_place_market_order(self, client, mock_hl):
        mock_hl["info"].user_state.return_value = {"marginSummary": {"accountValue": "1000", "totalMarginUsed": "0"}}
        mock_hl["info"].all_mids.return_value = {"BTC": "50000.0"}
        mock_hl["exchange"].market_open.return_value = {
            "response": {"data": {"statuses": [
                {"filled": {"oid": 100, "totalSz": "0.002", "avgPx": "50000"}}
            ]}}
        }
        order = client.place_market_order("BTCUSDT", OrderSide.BUY, 100.0)
        assert order.order_id == "100"
        assert order.status == OrderStatus.FILLED
        assert order.filled_qty == 0.002
        assert order.avg_fill_price == 50000.0
        mock_hl["exchange"].market_open.assert_called_once()

    def test_place_limit_order(self, client, mock_hl):
        mock_hl["exchange"].order.return_value = {
            "response": {"data": {"statuses": [{"resting": {"oid": 200}}]}}
        }
        order = client.place_limit_order("ETHUSDT", OrderSide.SELL, 2000.0, 0.05)
        assert order.order_id == "200"
        assert order.status == OrderStatus.OPEN
        assert order.price == 2000.0
        mock_hl["exchange"].order.assert_called_once_with(
            "ETH", False, 0.05, 2000.0,
            {"limit": {"tif": "Gtc"}},
            reduce_only=True,
        )

    def test_place_stop_order(self, client, mock_hl):
        mock_hl["exchange"].order.return_value = {
            "response": {"data": {"statuses": [{"resting": {"oid": 300}}]}}
        }
        order = client.place_stop_order("BTCUSDT", OrderSide.SELL, 48000.0, 0.002)
        assert order.order_id == "300"
        assert order.status == OrderStatus.OPEN
        mock_hl["exchange"].order.assert_called_once_with(
            "BTC", False, 0.002, 48000.0,
            {"trigger": {"isMarket": True, "triggerPx": "48000.0", "tpsl": "sl"}},
            reduce_only=True,
        )

    def test_cancel_order_success(self, client, mock_hl):
        mock_hl["exchange"].cancel.return_value = {"status": "ok"}
        assert client.cancel_order("BTCUSDT", "100") is True
        mock_hl["exchange"].cancel.assert_called_once_with("BTC", 100)

    def test_cancel_order_failure(self, client, mock_hl):
        mock_hl["exchange"].cancel.side_effect = Exception("not found")
        assert client.cancel_order("BTCUSDT", "100") is False

    def test_set_leverage(self, client, mock_hl):
        client.set_leverage("BTCUSDT", 2)
        mock_hl["exchange"].update_leverage.assert_called_once_with(2, "BTC", True)

    def test_set_leverage_idempotent(self, client, mock_hl):
        client.set_leverage("BTCUSDT", 2)
        client.set_leverage("BTCUSDT", 2)  # Second call should be skipped
        assert mock_hl["exchange"].update_leverage.call_count == 1

    def test_get_available_pairs(self, client):
        pairs = client.get_available_pairs()
        assert pairs == {"BTC", "ETH", "SOL"}

    def test_get_order_status_filled(self, client, mock_hl):
        mock_hl["info"].query_order_by_oid.return_value = {
            "status": "order",
            "order": {
                "order": {
                    "coin": "ETH",
                    "side": "A",
                    "limitPx": "2000.0",
                    "sz": "0.0",
                    "origSz": "0.05",
                    "oid": 200,
                },
                "status": "filled",
                "statusTimestamp": 123456,
            }
        }
        order = client.get_order_status("ETHUSDT", "200")
        assert order.status == OrderStatus.FILLED
        assert order.filled_qty == 0.05

    def test_get_order_status_unknown(self, client, mock_hl):
        mock_hl["info"].query_order_by_oid.return_value = {"status": "unknownOid"}
        order = client.get_order_status("ETHUSDT", "999")
        assert order.status == OrderStatus.CANCELED

    def test_close_position_market(self, client, mock_hl):
        mock_hl["exchange"].market_close.return_value = {
            "response": {"data": {"statuses": [
                {"filled": {"oid": 500, "totalSz": "0.01", "avgPx": "51000"}}
            ]}}
        }
        order = client.close_position_market("BTCUSDT")
        assert order.order_id == "500"
        assert order.status == OrderStatus.FILLED
        assert order.filled_qty == 0.01
        mock_hl["exchange"].market_close.assert_called_once_with("BTC", slippage=0.01)
