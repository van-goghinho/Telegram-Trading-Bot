"""Live bot configuration, extending BacktestConfig."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

from src.config import BacktestConfig


@dataclass
class LiveConfig(BacktestConfig):
    """Configuration for the live trading bot.

    Inherits all trading parameters from BacktestConfig (alloc, slots, fees, leverage).
    Adds exchange, Telegram, and monitoring parameters.
    """

    # Exchange (Hyperliquid)
    hl_private_key: str = ""
    hl_wallet_address: str = ""
    testnet: bool = True
    dry_run: bool = False

    # Telegram
    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    telegram_phone: str = ""
    signal_channel_id: int = 0
    alert_channel_id: int = 0
    momentum_scanner_channel_id: int = 0
    price_alert_channel_id: int = 0
    news_channel_id: int = 0

    # Monitoring
    abandoned_check_interval_hours: int = 1
    balance_sync_interval_hours: int = 1
    daily_report_hour_utc: int = 0

    # DB
    db_path: str = "data/output/live.db"

    @classmethod
    def from_env(cls, env_path: str | None = None) -> LiveConfig:
        """Load configuration from .env file and environment variables.

        Trading parameters use Hybrid 8s/10% defaults.
        """
        load_dotenv(env_path or ".env")

        return cls(
            # Hybrid 8s/10% defaults
            initial_capital=float(os.getenv("INITIAL_CAPITAL", "1000")),
            allocation_pct=10.0,
            max_open_positions=8,
            leverage=2,
            trading_fee_pct=0.025,
            ignore_duplicates=True,
            use_sl1_only=True,
            abandoned_timeout_days=30,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            min_capital_pct=1.0,
            # Exchange (Hyperliquid)
            hl_private_key=os.getenv("HL_PRIVATE_KEY", ""),
            hl_wallet_address=os.getenv("HL_WALLET_ADDRESS", ""),
            testnet=os.getenv("TESTNET", "true").lower() == "true",
            dry_run=os.getenv("DRY_RUN", "false").lower() == "true",
            # Telegram
            telegram_api_id=int(os.getenv("TELEGRAM_API_ID", "0")),
            telegram_api_hash=os.getenv("TELEGRAM_API_HASH", ""),
            telegram_phone=os.getenv("TELEGRAM_PHONE", ""),
            signal_channel_id=int(os.getenv("SIGNAL_CHANNEL_ID", "0")),
            alert_channel_id=int(os.getenv("ALERT_CHANNEL_ID", "0")),
            momentum_scanner_channel_id=int(os.getenv("MOMENTUM_SCANNER_CHANNEL_ID", "0")),
            price_alert_channel_id=int(os.getenv("PRICE_ALERT_CHANNEL_ID", "0")),
            news_channel_id=int(os.getenv("NEWS_CHANNEL_ID", "0")),
            # DB
            db_path=os.getenv("DB_PATH", "data/output/live.db"),
        )
