"""Hyperliquid exchange client using the official Python SDK."""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timezone

import eth_account
from hyperliquid.exchange import Exchange
from hyperliquid.info import Info
from hyperliquid.utils import constants

from src.bot.models import LiveOrder, OrderSide, OrderStatus, OrderType

logger = logging.getLogger(__name__)

# Retry config
MAX_RETRIES = 3
RETRY_DELAY_S = 2.0


def _extract_oid(result: dict) -> int:
    """Extract order ID from Hyperliquid SDK response."""
    statuses = result["response"]["data"]["statuses"]
    status = statuses[0]
    if "resting" in status:
        return status["resting"]["oid"]
    if "filled" in status:
        return status["filled"]["oid"]
    if "error" in status:
        raise RuntimeError(f"Hyperliquid order error: {status['error']}")
    raise RuntimeError(f"Unexpected order status: {status}")


def _extract_fill(result: dict) -> dict:
    """Extract fill info (avgPx, totalSz) from a filled order response."""
    statuses = result["response"]["data"]["statuses"]
    status = statuses[0]
    if "filled" in status:
        return {
            "avg_px": float(status["filled"]["avgPx"]),
            "total_sz": float(status["filled"]["totalSz"]),
        }
    return {}


class ExchangeClient:
    """Wrapper around Hyperliquid SDK for trading operations."""

    def __init__(
        self,
        private_key: str,
        wallet_address: str,
        testnet: bool = True,
    ):
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

        wallet = eth_account.Account.from_key(private_key)
        self.address = wallet_address

        self.info = Info(base_url, skip_ws=True)
        self.exchange = Exchange(wallet, base_url, account_address=wallet_address)

        # Cache available pairs and size decimals from meta
        meta = self.info.meta()
        self._sz_decimals: dict[str, int] = {}
        self._available_pairs: set[str] = set()
        for asset in meta["universe"]:
            name = asset["name"]
            self._available_pairs.add(name)
            self._sz_decimals[name] = asset["szDecimals"]

        self._leverage_set: set[str] = set()

        logger.info(
            "ExchangeClient initialized (testnet=%s, pairs=%d)",
            testnet, len(self._available_pairs),
        )

    def _retry(self, func, *args, **kwargs):
        """Execute a function with retry on errors."""
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning("Attempt %d/%d failed: %s", attempt, MAX_RETRIES, e)
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_DELAY_S)
        raise last_error

    def _format_pair(self, pair: str) -> str:
        """Convert signal pair format to Hyperliquid coin name (e.g. BTCUSDT -> BTC)."""
        return pair.replace("USDT", "")

    def _round_qty(self, coin: str, qty: float) -> float:
        """Round quantity to the correct szDecimals for a coin."""
        decimals = self._sz_decimals.get(coin, 2)
        factor = 10 ** decimals
        return math.floor(qty * factor) / factor

    def get_balance(self) -> dict[str, float]:
        """Get USDT balance from Hyperliquid margin summary."""
        state = self._retry(self.info.user_state, self.address)
        margin = state["marginSummary"]
        account_value = float(margin["accountValue"])
        margin_used = float(margin["totalMarginUsed"])
        return {
            "free": account_value - margin_used,
            "used": margin_used,
            "total": account_value,
        }

    def set_leverage(self, pair: str, leverage: int) -> None:
        """Set leverage for a pair (called once before first trade on that pair)."""
        if pair in self._leverage_set:
            return
        coin = self._format_pair(pair)
        try:
            self._retry(self.exchange.update_leverage, leverage, coin, True)
            self._leverage_set.add(pair)
            logger.info("Leverage set to %dx for %s", leverage, pair)
        except Exception as e:
            logger.warning("set_leverage for %s: %s", pair, e)
            self._leverage_set.add(pair)

    def place_market_order(
        self, pair: str, side: OrderSide, notional_usd: float
    ) -> LiveOrder:
        """Place a market order by notional USD value."""
        coin = self._format_pair(pair)

        # Fetch current price to calculate quantity
        all_mids = self._retry(self.info.all_mids)
        price = float(all_mids[coin])
        qty = self._round_qty(coin, notional_usd / price)

        if qty <= 0:
            return LiveOrder(
                order_id="", pair=pair, side=side,
                type=OrderType.MARKET, price=None, qty=0.0,
                status=OrderStatus.FAILED,
            )

        is_buy = side == OrderSide.BUY
        logger.info(
            "Placing market %s %s: notional=$%.2f, price=%.8f, qty=%.8f",
            side.value, pair, notional_usd, price, qty,
        )

        result = self._retry(self.exchange.market_open, coin, is_buy, qty, slippage=0.01)
        oid = _extract_oid(result)
        fill = _extract_fill(result)

        order = LiveOrder(
            order_id=str(oid),
            pair=pair,
            side=side,
            type=OrderType.MARKET,
            price=fill.get("avg_px", price),
            qty=qty,
            status=OrderStatus.FILLED if fill else OrderStatus.OPEN,
            filled_qty=fill.get("total_sz", 0.0),
            avg_fill_price=fill.get("avg_px", 0.0),
            timestamp=datetime.now(timezone.utc),
            raw=result,
        )
        logger.info("Market order placed: %s (status=%s)", order.order_id, order.status.value)
        return order

    def place_limit_order(
        self, pair: str, side: OrderSide, price: float, qty: float
    ) -> LiveOrder:
        """Place a limit order (used for TP orders)."""
        coin = self._format_pair(pair)
        qty = self._round_qty(coin, qty)
        is_buy = side == OrderSide.BUY

        logger.info(
            "Placing limit %s %s: price=%.8f, qty=%.8f",
            side.value, pair, price, qty,
        )

        result = self._retry(
            self.exchange.order,
            coin, is_buy, qty, price,
            {"limit": {"tif": "Gtc"}},
            reduce_only=True,
        )
        oid = _extract_oid(result)

        order = LiveOrder(
            order_id=str(oid),
            pair=pair,
            side=side,
            type=OrderType.LIMIT,
            price=price,
            qty=qty,
            status=OrderStatus.OPEN,
            filled_qty=0.0,
            avg_fill_price=0.0,
            timestamp=datetime.now(timezone.utc),
            raw=result,
        )
        logger.info("Limit order placed: %s", order.order_id)
        return order

    def place_stop_order(
        self, pair: str, side: OrderSide, stop_price: float, qty: float
    ) -> LiveOrder:
        """Place a stop-market order (used for SL)."""
        coin = self._format_pair(pair)
        qty = self._round_qty(coin, qty)
        is_buy = side == OrderSide.BUY
        
        stop_price_float = float(stop_price)

        logger.info(
            "Placing stop %s %s: stop_price=%.8f, qty=%.8f",
            side.value, pair, stop_price_float, qty,
        )

        result = self._retry(
            self.exchange.order,
            coin, is_buy, qty, stop_price_float,
            {"trigger": {"isMarket": True, "triggerPx": str(stop_price_float), "tpsl": "sl"}},
            reduce_only=True,
        )
        oid = _extract_oid(result)

        order = LiveOrder(
            order_id=str(oid),
            pair=pair,
            side=side,
            type=OrderType.STOP,
            price=stop_price_float,
            qty=qty,
            status=OrderStatus.OPEN,
            filled_qty=0.0,
            avg_fill_price=0.0,
            timestamp=datetime.now(timezone.utc),
            raw=result,
        )
        logger.info("Stop order placed: %s", order.order_id)
        return order

    def cancel_order(self, pair: str, order_id: str) -> bool:
        """Cancel an order. Returns True if successful."""
        coin = self._format_pair(pair)
        try:
            self._retry(self.exchange.cancel, coin, int(order_id))
            logger.info("Order %s canceled for %s", order_id, pair)
            return True
        except Exception as e:
            logger.warning("Failed to cancel order %s for %s: %s", order_id, pair, e)
            return False

    def get_order_status(self, pair: str, order_id: str) -> LiveOrder:
        """Fetch current status of an order."""
        result = self._retry(self.info.query_order_by_oid, self.address, int(order_id))

        if result["status"] == "unknownOid":
            return LiveOrder(
                order_id=order_id, pair=pair, side=OrderSide.SELL,
                type=OrderType.LIMIT, price=None, qty=0.0,
                status=OrderStatus.CANCELED,
            )

        order_data = result["order"]["order"]
        order_status = result["order"]["status"]

        status_map = {
            "open": OrderStatus.OPEN,
            "filled": OrderStatus.FILLED,
            "canceled": OrderStatus.CANCELED,
            "triggered": OrderStatus.FILLED,
        }

        orig_sz = float(order_data.get("origSz", order_data.get("sz", 0)))
        remaining_sz = float(order_data.get("sz", 0))

        return LiveOrder(
            order_id=order_id,
            pair=pair,
            side=OrderSide.SELL,
            type=OrderType.LIMIT,
            price=float(order_data.get("limitPx", 0)),
            qty=orig_sz,
            status=status_map.get(order_status, OrderStatus.PENDING),
            filled_qty=orig_sz - remaining_sz,
            avg_fill_price=float(order_data.get("limitPx", 0)),
            timestamp=datetime.now(timezone.utc),
            raw=result,
        )

    def close_position_market(self, pair: str) -> LiveOrder:
        """Close an entire position at market price using SDK market_close."""
        coin = self._format_pair(pair)
        try:
            result = self._retry(self.exchange.market_close, coin, slippage=0.01)
            oid = _extract_oid(result)
            fill = _extract_fill(result)

            return LiveOrder(
                order_id=str(oid),
                pair=pair,
                side=OrderSide.SELL,
                type=OrderType.MARKET,
                price=fill.get("avg_px"),
                qty=fill.get("total_sz", 0.0),
                status=OrderStatus.FILLED if fill else OrderStatus.OPEN,
                filled_qty=fill.get("total_sz", 0.0),
                avg_fill_price=fill.get("avg_px", 0.0),
                timestamp=datetime.now(timezone.utc),
                raw=result,
            )
        except Exception as e:
            logger.error("Failed to close position for %s: %s", pair, e)
            raise

    def get_available_pairs(self) -> set[str]:
        """Return the set of available coin names on Hyperliquid (e.g. {'BTC', 'ETH', ...})."""
        return set(self._available_pairs)


class DryRunExchangeClient(ExchangeClient):
    """Exchange client that logs orders but never places them.

    Connects to the real exchange for read operations (prices, balance, pairs)
    but returns fake orders for all mutating operations.
    """

    _next_oid: int = 1_000_000

    def _dry_oid(self) -> str:
        oid = str(self._next_oid)
        self._next_oid += 1
        return oid

    def set_leverage(self, pair: str, leverage: int) -> None:
        coin = self._format_pair(pair)
        logger.info("[DRY-RUN] Would set leverage %dx for %s", leverage, coin)
        self._leverage_set.add(pair)

    def place_market_order(
        self, pair: str, side: OrderSide, notional_usd: float
    ) -> LiveOrder:
        coin = self._format_pair(pair)
        all_mids = self._retry(self.info.all_mids)
        price = float(all_mids[coin])
        qty = self._round_qty(coin, notional_usd / price)

        logger.info(
            "[DRY-RUN] Market %s %s: notional=$%.2f, price=%.8f, qty=%.8f",
            side.value, pair, notional_usd, price, qty,
        )

        return LiveOrder(
            order_id=self._dry_oid(), pair=pair, side=side,
            type=OrderType.MARKET, price=price, qty=qty,
            status=OrderStatus.FILLED, filled_qty=qty,
            avg_fill_price=price, timestamp=datetime.now(timezone.utc),
            raw={"dry_run": True},
        )

    def place_limit_order(
        self, pair: str, side: OrderSide, price: float, qty: float
    ) -> LiveOrder:
        coin = self._format_pair(pair)
        qty = self._round_qty(coin, qty)
        logger.info(
            "[DRY-RUN] Limit %s %s: price=%.8f, qty=%.8f",
            side.value, pair, price, qty,
        )
        return LiveOrder(
            order_id=self._dry_oid(), pair=pair, side=side,
            type=OrderType.LIMIT, price=price, qty=qty,
            status=OrderStatus.OPEN,
            timestamp=datetime.now(timezone.utc), raw={"dry_run": True},
        )

    def place_stop_order(
        self, pair: str, side: OrderSide, stop_price: float, qty: float
    ) -> LiveOrder:
        coin = self._format_pair(pair)
        qty = self._round_qty(coin, qty)
        logger.info(
            "[DRY-RUN] Stop %s %s: stop=%.8f, qty=%.8f",
            side.value, pair, stop_price, qty,
        )
        return LiveOrder(
            order_id=self._dry_oid(), pair=pair, side=side,
            type=OrderType.STOP, price=stop_price, qty=qty,
            status=OrderStatus.OPEN,
            timestamp=datetime.now(timezone.utc), raw={"dry_run": True},
        )

    def cancel_order(self, pair: str, order_id: str) -> bool:
        logger.info("[DRY-RUN] Would cancel order %s for %s", order_id, pair)
        return True

    def get_order_status(self, pair: str, order_id: str) -> LiveOrder:
        return LiveOrder(
            order_id=order_id, pair=pair, side=OrderSide.SELL,
            type=OrderType.LIMIT, price=0.0, qty=0.0,
            status=OrderStatus.FILLED,
            timestamp=datetime.now(timezone.utc), raw={"dry_run": True},
        )

    def close_position_market(self, pair: str) -> LiveOrder:
        logger.info("[DRY-RUN] Would market close %s", pair)
        return LiveOrder(
            order_id=self._dry_oid(), pair=pair, side=OrderSide.SELL,
            type=OrderType.MARKET, price=0.0, qty=0.0,
            status=OrderStatus.FILLED,
            timestamp=datetime.now(timezone.utc), raw={"dry_run": True},
        )
