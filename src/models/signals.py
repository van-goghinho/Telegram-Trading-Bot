"""Pydantic models for Telegram trading signals and updates."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RiskLevel(BaseModel):
    level: Literal["Normal", "High", "Medium"]
    emoji: str
    reasons: list[str] = Field(default_factory=list)


class TradingSignal(BaseModel):
    """Parsed trading signal (all versions V1-V4)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: int
    pair: str
    timestamp: datetime
    version: Literal["v1", "v2", "v3", "v4"]

    entry: Decimal
    target_1: Decimal
    target_2: Decimal
    target_3: Decimal
    target_4: Decimal
    stop_loss_1: Decimal
    stop_loss_2: Optional[Decimal] = None

    volume_rank: Optional[int] = None
    volume_total_pairs: Optional[int] = None
    market_cap: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    tradingview_url: Optional[str] = None
    is_new: bool = False

    @field_validator("pair")
    @classmethod
    def validate_pair(cls, v: str) -> str:
        v = v.strip()
        if not v.endswith("USDT"):
            raise ValueError(f"Invalid pair format: {v}")
        return v

    @field_validator(
        "entry",
        "target_1",
        "target_2",
        "target_3",
        "target_4",
        "stop_loss_1",
        "stop_loss_2",
        mode="before",
    )
    @classmethod
    def parse_decimal(cls, v):
        if v is None:
            return v
        return Decimal(str(v))


class TPUpdate(BaseModel):
    """Take-profit update linked to a signal via reply_to_message_id."""

    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: int
    reply_to_message_id: int
    timestamp: datetime
    pair: str
    targets_hit: list[int]
    target_prices: dict[int, Decimal] = Field(default_factory=dict)

    @field_validator("pair")
    @classmethod
    def validate_pair(cls, v: str) -> str:
        return v.strip().upper()


class SLUpdate(BaseModel):
    """Stop-loss update linked to a signal via reply_to_message_id."""

    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: int
    reply_to_message_id: int
    timestamp: datetime
    pair: str
    stop_loss_number: int
    stop_loss_price: Decimal

    @field_validator("pair")
    @classmethod
    def validate_pair(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("stop_loss_price", mode="before")
    @classmethod
    def parse_decimal(cls, v):
        return Decimal(str(v))
