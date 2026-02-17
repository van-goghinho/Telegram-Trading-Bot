"""Models for live trading."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"


class OrderStatus(str, Enum):
    PENDING = "pending"
    OPEN = "open"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELED = "canceled"
    FAILED = "failed"


@dataclass
class LiveOrder:
    """Represents an order placed on the exchange."""

    order_id: str
    pair: str
    side: OrderSide
    type: OrderType
    price: float | None  # None for market orders
    qty: float
    status: OrderStatus
    filled_qty: float = 0.0
    avg_fill_price: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict = field(default_factory=dict)  # Raw Hyperliquid SDK response
