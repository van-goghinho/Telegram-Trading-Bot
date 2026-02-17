"""Entry point for the live trading bot."""

from __future__ import annotations

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from telethon import TelegramClient

from src.bot.alerter import Alerter
from src.bot.config import LiveConfig
from src.bot.engine import TradingEngine, run_periodic_tasks
from src.bot.exchange import DryRunExchangeClient, ExchangeClient
from src.bot.listener import TelegramListener
from src.bot.recovery import recover_state
from src.backtest.portfolio import Portfolio
from src.storage.live_schema import create_live_database

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log"),
    ],
)
logger = logging.getLogger(__name__)


async def main():
    # 1. Load config
    config = LiveConfig.from_env()
    logger.info(
        "Config loaded: capital=$%.0f, slots=%d, alloc=%.0f%%, leverage=%dx, testnet=%s",
        config.initial_capital, config.max_open_positions,
        config.allocation_pct, config.leverage, config.testnet,
    )

    # 2. Init DB
    Path(config.db_path).parent.mkdir(parents=True, exist_ok=True)
    db = create_live_database(config.db_path)
    logger.info("Database ready: %s", config.db_path)

    # 3. Init Exchange (Hyperliquid)
    ExchangeClass = DryRunExchangeClient if config.dry_run else ExchangeClient
    exchange = ExchangeClass(
        private_key=config.hl_private_key,
        wallet_address=config.hl_wallet_address,
        testnet=config.testnet,
    )
    if config.dry_run:
        logger.info("*** DRY-RUN MODE — no orders will be placed ***")
    balance = exchange.get_balance()
    logger.info("Exchange balance: $%.2f (free: $%.2f)", balance["total"], balance["free"])

    # Get available pairs for filtering
    allowed_pairs = exchange.get_available_pairs()
    logger.info("Available pairs on Hyperliquid: %d", len(allowed_pairs))

    # 4. Init Telegram
    telegram_client = TelegramClient(
        "bot_session",
        config.telegram_api_id,
        config.telegram_api_hash,
    )
    await telegram_client.start(phone=config.telegram_phone)
    logger.info("Telegram client connected")

    alerter = Alerter(telegram_client, config.alert_channel_id)

    # 5. Startup health check
    from src.bot.health import check_health
    health = await check_health(exchange, telegram_client, db)
    if not health.all_ok:
        logger.error("Startup health check FAILED: %s", health.errors)
        await alerter.alert_health_status(health)
        await telegram_client.disconnect()
        db.close()
        return
    logger.info("Health check OK (exchange latency: %.0fms)", health.exchange_latency_ms)

    # 6. Init Portfolio & Engine
    portfolio = Portfolio(config=config)
    engine = TradingEngine(
        config=config,
        portfolio=portfolio,
        exchange=exchange,
        alerter=alerter,
        db=db,
        allowed_pairs=allowed_pairs,
    )

    # 6. Recovery
    recovered = recover_state(portfolio, db, exchange)
    if recovered > 0:
        logger.info("Recovered %d open positions", recovered)

    # 7. Register listener
    listener = TelegramListener(
        client=telegram_client,
        signal_channel_id=config.signal_channel_id,
        on_signal=engine.on_signal,
        on_tp_update=engine.on_tp_update,
        on_sl_update=engine.on_sl_update,
    )
    listener.register()

    # 8. Alert bot started
    await alerter.alert_bot_started()
    logger.info("Bot started — listening for signals")

    # 9. Graceful shutdown handler
    shutdown_event = asyncio.Event()

    def _shutdown(sig, frame):
        logger.info("Shutdown signal received (%s)", sig)
        shutdown_event.set()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    # 10. Run listener + periodic tasks in parallel
    periodic_task = asyncio.create_task(run_periodic_tasks(engine))

    try:
        await shutdown_event.wait()
    finally:
        logger.info("Shutting down...")
        periodic_task.cancel()
        try:
            await periodic_task
        except asyncio.CancelledError:
            pass
        await alerter.alert_bot_stopped()
        await telegram_client.disconnect()
        db.close()
        logger.info("Bot stopped cleanly")


if __name__ == "__main__":
    asyncio.run(main())
