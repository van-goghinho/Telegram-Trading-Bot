"""Telegram channel listener using Telethon."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable, Awaitable

from telethon import TelegramClient, events

from src.models.signals import SLUpdate, TPUpdate, TradingSignal
from src.parser.detector import detect_message_type, detect_signal_version
from src.parser.extractor import extract_signal, extract_sl_update, extract_tp_update

logger = logging.getLogger(__name__)


def _telethon_to_dict(event) -> dict:
    """Convert a Telethon message event into a dict compatible with our parsers."""
    msg = event.message
    text = msg.text or ""

    return {
        "id": msg.id,
        "type": "message",
        "date": msg.date.isoformat() if msg.date else datetime.now(timezone.utc).isoformat(),
        "text": text,
        "text_entities": [{"text": text}],
        "reply_to_message_id": (
            msg.reply_to.reply_to_msg_id if msg.reply_to else None
        ),
    }


class TelegramListener:
    """Listens to a Telegram channel and dispatches parsed signals."""

    def __init__(
        self,
        client: TelegramClient,
        signal_channel_id: int,
        on_signal: Callable[[TradingSignal], Awaitable[None]],
        on_tp_update: Callable[[TPUpdate], Awaitable[None]],
        on_sl_update: Callable[[SLUpdate], Awaitable[None]],
    ):
        self.client = client
        self.signal_channel_id = signal_channel_id
        self._on_signal = on_signal
        self._on_tp_update = on_tp_update
        self._on_sl_update = on_sl_update

    def register(self) -> None:
        """Register the message handler on the Telethon client."""

        @self.client.on(events.NewMessage(chats=self.signal_channel_id))
        async def handler(event):
            await self._handle_message(event)

        logger.info("TelegramListener registered for channel %s", self.signal_channel_id)

    async def _handle_message(self, event) -> None:
        """Process an incoming message: detect type, extract, dispatch."""
        try:
            msg_dict = _telethon_to_dict(event)
            text = msg_dict["text"]
            msg_id = msg_dict["id"]

            msg_type = detect_message_type(msg_dict)
            logger.info("Message %d: type=%s", msg_id, msg_type)

            if msg_type == "ignore":
                return

            timestamp = datetime.fromisoformat(msg_dict["date"])

            if msg_type == "signal":
                await self._process_signal(text, msg_id, timestamp)
            elif msg_type == "tp_update":
                await self._process_tp_update(text, msg_id, msg_dict, timestamp)
            elif msg_type == "sl_update":
                await self._process_sl_update(text, msg_id, msg_dict, timestamp)

        except Exception as e:
            logger.error("Error processing message: %s", e, exc_info=True)

    async def _process_signal(self, text: str, msg_id: int, timestamp: datetime) -> None:
        """Extract and dispatch a trading signal."""
        version = detect_signal_version(text, timestamp)
        if not version:
            logger.warning("Message %d: could not detect signal version", msg_id)
            return

        data = extract_signal(text, version)
        if not data:
            logger.warning("Message %d: failed to extract signal", msg_id)
            return

        signal = TradingSignal(
            message_id=msg_id,
            timestamp=timestamp,
            version=version,
            **data,
        )
        logger.info("Signal detected: %s @ %s (msg %d)", signal.pair, signal.entry, msg_id)
        await self._on_signal(signal)

    async def _process_tp_update(
        self, text: str, msg_id: int, msg_dict: dict, timestamp: datetime
    ) -> None:
        """Extract and dispatch a TP update."""
        data = extract_tp_update(text)
        if not data:
            logger.warning("Message %d: failed to extract TP update", msg_id)
            return

        update = TPUpdate(
            message_id=msg_id,
            reply_to_message_id=msg_dict["reply_to_message_id"],
            timestamp=timestamp,
            **data,
        )
        logger.info(
            "TP update: %s targets %s (reply to %d)",
            update.pair, update.targets_hit, update.reply_to_message_id,
        )
        await self._on_tp_update(update)

    async def _process_sl_update(
        self, text: str, msg_id: int, msg_dict: dict, timestamp: datetime
    ) -> None:
        """Extract and dispatch an SL update."""
        data = extract_sl_update(text)
        if not data:
            logger.warning("Message %d: failed to extract SL update", msg_id)
            return

        update = SLUpdate(
            message_id=msg_id,
            reply_to_message_id=msg_dict["reply_to_message_id"],
            timestamp=timestamp,
            **data,
        )
        logger.info(
            "SL update: %s SL%d (reply to %d)",
            update.pair, update.stop_loss_number, update.reply_to_message_id,
        )
        await self._on_sl_update(update)
