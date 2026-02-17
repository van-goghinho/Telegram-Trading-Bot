"""Health checks for the trading bot."""

from __future__ import annotations

import logging
import sqlite3
import time
from dataclasses import dataclass, field

from src.bot.exchange import ExchangeClient

logger = logging.getLogger(__name__)


@dataclass
class HealthStatus:
    """Result of a health check."""

    exchange_ok: bool = False
    exchange_latency_ms: float = 0.0
    telegram_ok: bool = False
    db_ok: bool = False
    errors: list[str] = field(default_factory=list)

    @property
    def all_ok(self) -> bool:
        return self.exchange_ok and self.telegram_ok and self.db_ok


async def check_health(
    exchange: ExchangeClient,
    telegram_client,
    db: sqlite3.Connection,
) -> HealthStatus:
    """Run health checks on all bot components."""
    status = HealthStatus()

    # 1. Exchange connectivity + latency
    try:
        t0 = time.monotonic()
        exchange.get_balance()
        status.exchange_latency_ms = (time.monotonic() - t0) * 1000
        status.exchange_ok = True
    except Exception as e:
        status.errors.append(f"Exchange: {e}")

    # 2. Telegram connectivity
    try:
        status.telegram_ok = telegram_client.is_connected()
        if not status.telegram_ok:
            status.errors.append("Telegram: client disconnected")
    except Exception as e:
        status.errors.append(f"Telegram: {e}")

    # 3. DB integrity
    try:
        db.execute("SELECT count(*) FROM live_positions")
        status.db_ok = True
    except Exception as e:
        status.errors.append(f"DB: {e}")

    return status
