"""Tests for health checks."""

import sqlite3
from unittest.mock import MagicMock

import pytest

from src.bot.health import HealthStatus, check_health


@pytest.fixture
def mock_exchange():
    exchange = MagicMock()
    exchange.get_balance.return_value = {"free": 900, "used": 100, "total": 1000}
    return exchange


@pytest.fixture
def mock_telegram():
    client = MagicMock()
    client.is_connected.return_value = True
    return client


@pytest.fixture
def mock_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE live_positions (id INTEGER PRIMARY KEY)")
    return db


class TestHealthStatus:
    def test_all_ok(self):
        h = HealthStatus(exchange_ok=True, telegram_ok=True, db_ok=True)
        assert h.all_ok is True

    def test_exchange_fail(self):
        h = HealthStatus(exchange_ok=False, telegram_ok=True, db_ok=True)
        assert h.all_ok is False

    def test_telegram_fail(self):
        h = HealthStatus(exchange_ok=True, telegram_ok=False, db_ok=True)
        assert h.all_ok is False

    def test_db_fail(self):
        h = HealthStatus(exchange_ok=True, telegram_ok=True, db_ok=False)
        assert h.all_ok is False


class TestCheckHealth:
    @pytest.mark.asyncio
    async def test_all_ok(self, mock_exchange, mock_telegram, mock_db):
        health = await check_health(mock_exchange, mock_telegram, mock_db)
        assert health.all_ok is True
        assert health.exchange_latency_ms > 0
        assert health.errors == []

    @pytest.mark.asyncio
    async def test_exchange_failure(self, mock_exchange, mock_telegram, mock_db):
        mock_exchange.get_balance.side_effect = Exception("connection refused")
        health = await check_health(mock_exchange, mock_telegram, mock_db)
        assert health.exchange_ok is False
        assert health.all_ok is False
        assert any("Exchange" in e for e in health.errors)

    @pytest.mark.asyncio
    async def test_telegram_disconnected(self, mock_exchange, mock_telegram, mock_db):
        mock_telegram.is_connected.return_value = False
        health = await check_health(mock_exchange, mock_telegram, mock_db)
        assert health.telegram_ok is False
        assert health.all_ok is False

    @pytest.mark.asyncio
    async def test_db_failure(self, mock_exchange, mock_telegram):
        db = sqlite3.connect(":memory:")  # No live_positions table
        health = await check_health(mock_exchange, mock_telegram, db)
        assert health.db_ok is False
        assert health.all_ok is False
