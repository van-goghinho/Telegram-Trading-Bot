"""Telegram alerter: sends trading notifications to a dedicated channel."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from telethon import TelegramClient

from src.bot.models import LiveOrder
from src.models.signals import TradingSignal

logger = logging.getLogger(__name__)


class Alerter:
    """Sends formatted alert messages to a Telegram channel."""

    def __init__(self, client: TelegramClient, alert_channel_id: int):
        self.client = client
        self.channel_id = alert_channel_id

    async def _send(self, text: str) -> None:
        """Send a message to the alert channel."""
        try:
            await self.client.send_message(self.channel_id, text)
        except Exception as e:
            logger.error("Failed to send alert: %s", e)

    async def alert_position_opened(
        self,
        signal: TradingSignal,
        alloc: float,
        order: LiveOrder,
    ) -> None:
        msg = (
            f"\U0001f7e2 **Position Opened**\n"
            f"Pair: `{signal.pair}`\n"
            f"Entry: `{signal.entry}`\n"
            f"Allocation: `${alloc:.2f}`\n"
            f"Targets: {signal.target_1} / {signal.target_2} / {signal.target_3} / {signal.target_4}\n"
            f"SL: `{signal.stop_loss_1}`\n"
            f"Order: `{order.order_id}` (filled qty: {order.filled_qty:.6f})"
        )
        await self._send(msg)

    async def alert_tp_hit(
        self,
        pair: str,
        tp_level: int,
        pnl: float,
        roi: float,
    ) -> None:
        msg = (
            f"\U0001f3af **TP{tp_level} Hit**\n"
            f"Pair: `{pair}`\n"
            f"PnL: `{pnl:+.4f}` USDT\n"
            f"ROI: `{roi:+.2f}%`"
        )
        await self._send(msg)

    async def alert_sl_hit(self, pair: str, pnl: float, roi: float) -> None:
        msg = (
            f"\U0001f6d1 **Stop Loss Hit**\n"
            f"Pair: `{pair}`\n"
            f"PnL: `{pnl:+.4f}` USDT\n"
            f"ROI: `{roi:+.2f}%`"
        )
        await self._send(msg)

    async def alert_abandoned(self, pair: str) -> None:
        msg = (
            f"\u23f1\ufe0f **Position Abandoned** (30d timeout)\n"
            f"Pair: `{pair}`"
        )
        await self._send(msg)

    async def alert_error(self, context: str, error: str) -> None:
        msg = (
            f"\u26a0\ufe0f **Error**\n"
            f"Context: `{context}`\n"
            f"Error: `{error}`"
        )
        await self._send(msg)

    async def alert_daily_summary(self, summary: str) -> None:
        msg = f"\U0001f4ca **Daily Summary**\n{summary}"
        await self._send(msg)

    async def alert_bot_started(self) -> None:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        await self._send(f"\U0001f916 **Bot Started** at {now}")

    async def alert_bot_stopped(self) -> None:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        await self._send(f"\U0001f916 **Bot Stopped** at {now}")

    async def alert_health_status(self, health) -> None:
        icon = "\u2705" if health.all_ok else "\u274c"
        lines = [
            f"{icon} **Health Check**",
            f"Exchange: {'OK' if health.exchange_ok else 'FAIL'} ({health.exchange_latency_ms:.0f}ms)",
            f"Telegram: {'OK' if health.telegram_ok else 'FAIL'}",
            f"DB: {'OK' if health.db_ok else 'FAIL'}",
        ]
        if health.errors:
            lines.append("Errors: " + "; ".join(health.errors))
        await self._send("\n".join(lines))

    async def alert_sync_discrepancy(self, discrepancies: list[str]) -> None:
        items = "\n".join(f"- {d}" for d in discrepancies)
        await self._send(f"\u26a0\ufe0f **Position Sync Mismatch**\n{items}")
