"""Trading engine: orchestrates signals, positions, and exchange orders."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

from src.backtest.portfolio import Portfolio
from src.backtest.position import Position
from src.bot.alerter import Alerter
from src.bot.config import LiveConfig
from src.bot.exchange import ExchangeClient
from src.bot.models import LiveOrder, OrderSide, OrderStatus
from src.models.signals import SLUpdate, TPUpdate, TradingSignal
from src.storage.live_repository import (
    delete_live_position,
    log_error,
    save_live_order,
    save_live_position,
    update_live_position,
)

logger = logging.getLogger(__name__)


class TradingEngine:
    """Core trading logic: receives signals, manages positions via exchange."""

    def __init__(
        self,
        config: LiveConfig,
        portfolio: Portfolio,
        exchange: ExchangeClient,
        alerter: Alerter,
        db: sqlite3.Connection,
        allowed_pairs: set[str] | None = None,
    ):
        self.config = config
        self.portfolio = portfolio
        self.exchange = exchange
        self.alerter = alerter
        self.db = db
        self.allowed_pairs = allowed_pairs

    async def on_signal(self, signal: TradingSignal) -> None:
        """Handle a new trading signal."""
        pair = signal.pair
        entry = float(signal.entry)
        tp1 = float(signal.target_1)
        sl1 = float(signal.stop_loss_1)

        # Filter pairs not available on exchange
        if self.allowed_pairs is not None:
            coin = pair.replace("USDT", "")
            if coin not in self.allowed_pairs:
                logger.info("Signal %s skipped: pair not available on exchange", pair)
                return

        # Check portfolio constraints
        ok, reason = self.portfolio.can_open(pair, entry, tp1, sl1)
        if not ok:
            logger.info("Signal %s rejected: %s", pair, reason)
            if reason == "duplicate":
                self.portfolio.signals_ignored_duplicate += 1
            elif reason == "max_positions":
                self.portfolio.signals_ignored_max_positions += 1
            elif reason == "insufficient_capital":
                self.portfolio.signals_ignored_capital += 1
            elif reason == "invalid_prices":
                self.portfolio.signals_ignored_invalid += 1
            return

        # Calculate allocation
        alloc_pct = self.portfolio.current_allocation_pct
        alloc = self.portfolio.available_capital * (alloc_pct / 100.0)
        notional = alloc * self.config.leverage

        # Set leverage if first trade on this pair
        try:
            self.exchange.set_leverage(pair, self.config.leverage)
        except Exception as e:
            logger.error("Failed to set leverage for %s: %s", pair, e)
            await self._handle_error("set_leverage", pair, e)
            return

        # Place market buy order
        try:
            entry_order = self.exchange.place_market_order(pair, OrderSide.BUY, notional)
        except Exception as e:
            logger.error("Failed to place entry order for %s: %s", pair, e)
            await self._handle_error("entry_order", pair, e)
            return

        if entry_order.status == OrderStatus.FAILED:
            logger.error("Entry order failed for %s", pair)
            await self.alerter.alert_error("entry_order", f"Order failed for {pair}")
            return

        save_live_order(self.db, entry_order, signal.message_id)

        filled_qty = entry_order.filled_qty
        if filled_qty <= 0:
            logger.error("Entry order filled_qty=0 for %s", pair)
            await self.alerter.alert_error("entry_order", f"Zero fill for {pair}")
            return

        targets = [
            float(signal.target_1), float(signal.target_2),
            float(signal.target_3), float(signal.target_4),
        ]

        # Open position in portfolio
        now = datetime.now(timezone.utc)
        pos = Position(
            signal_message_id=signal.message_id,
            pair=pair,
            entry_price=entry_order.avg_fill_price or entry,
            targets=targets,
            stop_loss=sl1,
            allocated_capital=alloc,
            open_timestamp=now,
            tp_exit_pcts=list(self.config.tp_exit_pcts),
            trading_fee_pct=self.config.trading_fee_pct,
            leverage=self.config.leverage,
            entry_order_id=entry_order.order_id,
        )

        # Track in portfolio
        self.portfolio.available_capital -= alloc
        self.portfolio.engaged_capital += alloc
        self.portfolio.positions[signal.message_id] = pos
        self.portfolio.pair_positions[pair] = signal.message_id
        self.portfolio.signals_opened += 1

        # Place TP limit orders
        for tp_level in range(1, 5):
            tp_price = targets[tp_level - 1]
            tp_qty = filled_qty * (self.config.tp_exit_pcts[tp_level - 1] / 100.0)
            if tp_qty <= 0:
                continue
            try:
                tp_order = self.exchange.place_limit_order(
                    pair, OrderSide.SELL, tp_price, tp_qty,
                )
                pos.tp_order_ids[tp_level] = tp_order.order_id
                save_live_order(self.db, tp_order, signal.message_id)
            except Exception as e:
                logger.error("Failed to place TP%d for %s: %s", tp_level, pair, e)

        # Place SL stop order
        try:
            sl_order = self.exchange.place_stop_order(
                pair, OrderSide.SELL, sl1, filled_qty,
            )
            pos.sl_order_id = sl_order.order_id
            save_live_order(self.db, sl_order, signal.message_id)
        except Exception as e:
            logger.error("Failed to place SL for %s: %s", pair, e)

        # Save to DB
        save_live_position(self.db, pos)

        await self.alerter.alert_position_opened(signal, alloc, entry_order)
        logger.info(
            "Position opened: %s, alloc=$%.2f, qty=%.8f",
            pair, alloc, filled_qty,
        )

    async def on_tp_update(self, update: TPUpdate) -> None:
        """Handle a TP hit update."""
        pos = self.portfolio.get_position_by_signal(update.reply_to_message_id)
        if pos is None:
            logger.warning(
                "TP update for unknown signal %d (pair: %s)",
                update.reply_to_message_id, update.pair,
            )
            return

        now = datetime.now(timezone.utc)

        for tp_level in sorted(update.targets_hit):
            if tp_level in pos.tps_hit:
                continue

            # Check if TP order was filled on exchange
            tp_order_id = pos.tp_order_ids.get(tp_level)
            if tp_order_id:
                try:
                    order_status = self.exchange.get_order_status(pos.pair, tp_order_id)
                    if order_status.status != OrderStatus.FILLED:
                        # Force close at market for this portion
                        logger.info("TP%d order not filled, closing at market", tp_level)
                except Exception as e:
                    logger.warning("Could not check TP%d order: %s", tp_level, e)

            # Apply TP in position model
            pos.apply_tp(tp_level, now)

            # Alert for this TP level
            tp_pnl = sum(c.pnl for c in pos.closes if c.tp_level == tp_level)
            await self.alerter.alert_tp_hit(pos.pair, tp_level, tp_pnl, pos.roi_pct)

        # Update SL order quantity (reduce proportionally)
        if pos.sl_order_id and not pos.is_closed and pos.remaining_pct < 100.0:
            try:
                self.exchange.cancel_order(pos.pair, pos.sl_order_id)
                # Re-place SL with reduced quantity
                entry_order_status = self.exchange.get_order_status(
                    pos.pair, pos.entry_order_id
                )
                original_qty = entry_order_status.filled_qty
                remaining_qty = original_qty * (pos.remaining_pct / 100.0)
                if remaining_qty > 0:
                    new_sl = self.exchange.place_stop_order(
                        pos.pair, OrderSide.SELL, pos.stop_loss, remaining_qty,
                    )
                    pos.sl_order_id = new_sl.order_id
                    save_live_order(self.db, new_sl, pos.signal_message_id)
            except Exception as e:
                logger.error("Failed to update SL for %s: %s", pos.pair, e)

        if pos.is_closed:
            self.portfolio.close_position(pos, now, "tp")
            delete_live_position(self.db, pos.signal_message_id)
        else:
            update_live_position(self.db, pos)

    async def on_sl_update(self, update: SLUpdate) -> None:
        """Handle a SL hit update."""
        pos = self.portfolio.get_position_by_signal(update.reply_to_message_id)
        if pos is None:
            logger.warning(
                "SL update for unknown signal %d (pair: %s)",
                update.reply_to_message_id, update.pair,
            )
            return

        now = datetime.now(timezone.utc)

        # Check if SL order was filled
        if pos.sl_order_id:
            try:
                order_status = self.exchange.get_order_status(pos.pair, pos.sl_order_id)
                if order_status.status != OrderStatus.FILLED:
                    # Force close at market
                    logger.info("SL order not filled for %s, closing at market", pos.pair)
                    try:
                        self.exchange.close_position_market(pos.pair)
                    except Exception as e:
                        logger.error("Failed to market close %s: %s", pos.pair, e)
            except Exception as e:
                logger.warning("Could not check SL order: %s", e)

        # Cancel remaining TP orders
        for tp_level, tp_order_id in pos.tp_order_ids.items():
            if tp_level not in pos.tps_hit:
                try:
                    self.exchange.cancel_order(pos.pair, tp_order_id)
                except Exception as e:
                    logger.warning("Failed to cancel TP%d order: %s", tp_level, e)

        # Apply SL in position model
        pos.apply_sl(now)
        self.portfolio.close_position(pos, now, "sl")
        delete_live_position(self.db, pos.signal_message_id)

        await self.alerter.alert_sl_hit(pos.pair, pos.total_pnl, pos.roi_pct)
        logger.info("SL hit for %s: PnL=%.4f", pos.pair, pos.total_pnl)

    async def check_abandoned_positions(self) -> None:
        """Check for positions that have been open too long (30d timeout)."""
        now = datetime.now(timezone.utc)
        timeout = timedelta(days=self.config.abandoned_timeout_days)

        for pos in list(self.portfolio.positions.values()):
            if pos.is_closed:
                continue
            if now - pos.open_timestamp < timeout:
                continue

            logger.info("Abandoning position %s (open since %s)", pos.pair, pos.open_timestamp)

            # Cancel all open orders
            for tp_level, tp_order_id in pos.tp_order_ids.items():
                if tp_level not in pos.tps_hit:
                    try:
                        self.exchange.cancel_order(pos.pair, tp_order_id)
                    except Exception:
                        pass
            if pos.sl_order_id:
                try:
                    self.exchange.cancel_order(pos.pair, pos.sl_order_id)
                except Exception:
                    pass

            # Close at market
            try:
                self.exchange.close_position_market(pos.pair)
            except Exception as e:
                logger.error("Failed to close abandoned %s: %s", pos.pair, e)

            pos.apply_abandoned(now)
            self.portfolio.close_position(pos, now, "abandoned")
            delete_live_position(self.db, pos.signal_message_id)
            await self.alerter.alert_abandoned(pos.pair)

    async def sync_balance(self) -> None:
        """Sync portfolio balance with exchange."""
        try:
            balance = self.exchange.get_balance()
            logger.info(
                "Exchange balance: free=%.2f, used=%.2f, total=%.2f | "
                "Portfolio: available=%.2f, engaged=%.2f, total=%.2f",
                balance["free"], balance["used"], balance["total"],
                self.portfolio.available_capital,
                self.portfolio.engaged_capital,
                self.portfolio.total_capital,
            )
        except Exception as e:
            logger.error("Balance sync failed: %s", e)

    async def send_daily_summary(self) -> None:
        """Send daily performance summary."""
        portfolio = self.portfolio
        open_count = len(portfolio.positions)
        closed_count = len(portfolio.closed_positions)
        total_pnl = portfolio.cumulative_pnl
        roi = (total_pnl / self.config.initial_capital) * 100 if self.config.initial_capital > 0 else 0

        summary = (
            f"Capital: `${portfolio.total_capital:.2f}`\n"
            f"Open positions: `{open_count}`\n"
            f"Closed positions: `{closed_count}`\n"
            f"Cumulative PnL: `{total_pnl:+.2f}` USDT\n"
            f"ROI: `{roi:+.2f}%`"
        )
        await self.alerter.alert_daily_summary(summary)

    async def check_health(self) -> None:
        """Run health checks and alert on failures."""
        from src.bot.health import check_health

        health = await check_health(self.exchange, self.alerter.client, self.db)
        if not health.all_ok:
            logger.warning("Health check failed: %s", health.errors)
            await self.alerter.alert_health_status(health)
        else:
            logger.info(
                "Health check OK (exchange latency: %.0fms)",
                health.exchange_latency_ms,
            )

    async def sync_positions(self) -> None:
        """Check exchange vs DB position consistency."""
        from src.bot.sync import sync_positions

        discrepancies = sync_positions(self)
        if discrepancies:
            logger.warning("Position sync discrepancies:\n%s", "\n".join(discrepancies))
            await self.alerter.alert_sync_discrepancy(discrepancies)
        else:
            logger.info(
                "Position sync OK: %d positions match",
                len(self.portfolio.positions),
            )

    async def _handle_error(self, context: str, pair: str, error: Exception) -> None:
        """Log error to DB and send alert."""
        error_msg = f"{pair}: {error}"
        log_error(self.db, context, error_msg)
        await self.alerter.alert_error(context, error_msg)


async def run_periodic_tasks(engine: TradingEngine) -> None:
    """Run periodic tasks: abandoned check, balance sync, health, sync, daily report."""
    last_daily = None

    while True:
        try:
            now = datetime.now(timezone.utc)

            # Hourly tasks
            await engine.check_abandoned_positions()
            await engine.sync_balance()
            await engine.sync_positions()
            await engine.check_health()

            # Daily report at configured hour
            if last_daily is None or now.date() > last_daily:
                if now.hour >= engine.config.daily_report_hour_utc:
                    await engine.send_daily_summary()
                    last_daily = now.date()

        except Exception as e:
            logger.error("Periodic task error: %s", e, exc_info=True)

        await asyncio.sleep(3600)  # Sleep 1 hour
