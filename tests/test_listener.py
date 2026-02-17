"""Tests for TelegramListener message dispatching."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.bot.listener import TelegramListener, _telethon_to_dict


def _make_event(text: str, msg_id: int = 1, reply_to_msg_id: int | None = None):
    """Create a mock Telethon message event."""
    msg = MagicMock()
    msg.id = msg_id
    msg.text = text
    msg.date = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    if reply_to_msg_id is not None:
        msg.reply_to = MagicMock()
        msg.reply_to.reply_to_msg_id = reply_to_msg_id
    else:
        msg.reply_to = None

    event = MagicMock()
    event.message = msg
    return event


@pytest.fixture
def listener():
    """Create a TelegramListener with mock callbacks."""
    client = MagicMock()
    on_signal = AsyncMock()
    on_tp = AsyncMock()
    on_sl = AsyncMock()
    listener = TelegramListener(
        client=client,
        signal_channel_id=123,
        on_signal=on_signal,
        on_tp_update=on_tp,
        on_sl_update=on_sl,
    )
    return listener, on_signal, on_tp, on_sl


class TestTelethonToDict:
    def test_basic_message(self):
        event = _make_event("Hello world", msg_id=42)
        d = _telethon_to_dict(event)
        assert d["id"] == 42
        assert d["text"] == "Hello world"
        assert d["reply_to_message_id"] is None

    def test_reply_message(self):
        event = _make_event("Reply", msg_id=43, reply_to_msg_id=10)
        d = _telethon_to_dict(event)
        assert d["reply_to_message_id"] == 10


class TestListenerDispatch:
    @pytest.mark.asyncio
    async def test_signal_dispatched(self, listener):
        listener_obj, on_signal, on_tp, on_sl = listener
        text = (
            "BTCUSDT\n\nEntry: 50000\n\n"
            "Target 1: 51000\nTarget 2: 52000\nTarget 3: 53000\nTarget 4: 54000\n\n"
            "Stop loss: 49000"
        )
        event = _make_event(text, msg_id=100)
        await listener_obj._handle_message(event)
        on_signal.assert_awaited_once()
        signal = on_signal.call_args[0][0]
        assert signal.pair == "BTCUSDT"
        assert signal.message_id == 100

    @pytest.mark.asyncio
    async def test_tp_update_dispatched(self, listener):
        listener_obj, on_signal, on_tp, on_sl = listener
        text = "BTCUSDT\n🎯 Target 1: 51000 ✅"
        event = _make_event(text, msg_id=101, reply_to_msg_id=100)
        await listener_obj._handle_message(event)
        on_tp.assert_awaited_once()
        update = on_tp.call_args[0][0]
        assert update.pair == "BTCUSDT"
        assert 1 in update.targets_hit

    @pytest.mark.asyncio
    async def test_sl_update_dispatched(self, listener):
        listener_obj, on_signal, on_tp, on_sl = listener
        text = "BTCUSDT\n🛑 Stop loss 1: 49000 🛑"
        event = _make_event(text, msg_id=102, reply_to_msg_id=100)
        await listener_obj._handle_message(event)
        on_sl.assert_awaited_once()
        update = on_sl.call_args[0][0]
        assert update.pair == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_ignore_daily_result(self, listener):
        listener_obj, on_signal, on_tp, on_sl = listener
        text = "📅 01/15/2025 Daily Results"
        event = _make_event(text, msg_id=200)
        await listener_obj._handle_message(event)
        on_signal.assert_not_awaited()
        on_tp.assert_not_awaited()
        on_sl.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_ignore_momentum(self, listener):
        listener_obj, on_signal, on_tp, on_sl = listener
        text = "⚡⚡⚡ BTC price decreased -2.00%"
        event = _make_event(text, msg_id=201)
        await listener_obj._handle_message(event)
        on_signal.assert_not_awaited()
