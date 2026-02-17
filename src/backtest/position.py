"""Position tracking with progressive TP exits and PnL calculation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal


@dataclass
class PositionClose:
    """Record of a partial or full position close."""

    tp_level: int | None  # 1-4 for TP, None for SL/ABANDONED/LIQUIDATED
    close_type: Literal["tp", "sl", "abandoned", "liquidated"]
    price: float
    size_pct: float  # % of original position closed
    pnl: float
    timestamp: datetime | None = None


@dataclass
class Position:
    """Tracks a single trade from open to close.

    Manages progressive TP exits: at each TP level, a configured percentage
    of the ORIGINAL position is closed. The remaining position stays open
    until the next TP or SL.
    """

    signal_message_id: int
    pair: str
    entry_price: float
    targets: list[float]  # [TP1, TP2, TP3, TP4]
    stop_loss: float
    allocated_capital: float
    open_timestamp: datetime
    tp_exit_pcts: list[float]  # [25, 25, 25, 25] = % of original closed at each TP
    trading_fee_pct: float = 0.0  # Fee in %, applied on entry and exit notional
    leverage: int = 1  # 1 = no leverage

    # Live trading order IDs (optional, unused in backtest)
    entry_order_id: str | None = None
    tp_order_ids: dict[int, str] = field(default_factory=dict)  # tp_level → order_id
    sl_order_id: str | None = None

    # State
    remaining_pct: float = 100.0  # % of original position still open
    is_closed: bool = False
    liquidated: bool = False
    closes: list[PositionClose] = field(default_factory=list)
    tps_hit: set[int] = field(default_factory=set)
    sl_hit: bool = False
    close_timestamp: datetime | None = None

    @property
    def liquidation_price(self) -> float:
        """Price at which the position gets liquidated (LONG only).

        At this price, unrealized loss = 100% of margin.
        Formula: entry * (1 - 1/leverage). At 1x, returns 0 (no liquidation).
        """
        if self.leverage <= 1:
            return 0.0
        return self.entry_price * (1.0 - 1.0 / self.leverage)

    @property
    def total_pnl(self) -> float:
        """Total realized PnL across all closes."""
        return sum(c.pnl for c in self.closes)

    @property
    def roi_pct(self) -> float:
        """Return on investment as percentage."""
        if self.allocated_capital == 0:
            return 0.0
        return (self.total_pnl / self.allocated_capital) * 100

    @property
    def exit_reason(self) -> str:
        """Summary of how position was closed."""
        if not self.is_closed:
            return "open"
        if self.liquidated:
            if self.tps_hit:
                return f"TP{max(self.tps_hit)}+LIQ"
            return "LIQUIDATED"
        if self.sl_hit:
            if self.tps_hit:
                return f"TP{max(self.tps_hit)}+SL"
            return "SL"
        if self.tps_hit:
            return f"TP{max(self.tps_hit)}"
        return "ABANDONED"

    def apply_tp(self, tp_level: int, timestamp: datetime | None = None) -> bool:
        """Apply a take-profit hit. Returns True if position state changed.

        Closes tp_exit_pcts[tp_level-1] % of the ORIGINAL position at the TP price.
        If this was the last TP (TP4) or remaining_pct reaches 0, closes the position.
        """
        if self.is_closed or self.sl_hit:
            return False
        if tp_level in self.tps_hit:
            return False  # Idempotent
        if tp_level < 1 or tp_level > 4:
            return False

        self.tps_hit.add(tp_level)

        # Also mark all lower TPs as hit (TP3 implies TP1+TP2 were hit)
        for i in range(1, tp_level):
            if i not in self.tps_hit:
                self.tps_hit.add(i)
                self._close_partial(i, "tp", self.targets[i - 1], timestamp)

        self._close_partial(tp_level, "tp", self.targets[tp_level - 1], timestamp)

        if self.remaining_pct <= 0.01 or tp_level == 4:
            self._finalize(timestamp)

        return True

    def apply_liquidation(self, timestamp: datetime | None = None) -> bool:
        """Liquidate position: lose 100% of remaining margin."""
        if self.is_closed:
            return False

        self.liquidated = True

        if self.remaining_pct > 0.01:
            # Lose entire remaining margin
            margin = self.allocated_capital * (self.remaining_pct / 100.0)
            self.closes.append(PositionClose(
                tp_level=None,
                close_type="liquidated",
                price=self.liquidation_price,
                size_pct=self.remaining_pct,
                pnl=-margin,
                timestamp=timestamp,
            ))
            self.remaining_pct = 0.0

        self._finalize(timestamp)
        return True

    def apply_sl(self, timestamp: datetime | None = None) -> bool:
        """Apply stop-loss hit. Closes remaining position at SL price."""
        if self.is_closed or self.sl_hit:
            return False

        self.sl_hit = True

        if self.remaining_pct > 0.01:
            pnl = self._calc_pnl(self.stop_loss, self.remaining_pct)
            self.closes.append(PositionClose(
                tp_level=None,
                close_type="sl",
                price=self.stop_loss,
                size_pct=self.remaining_pct,
                pnl=pnl,
                timestamp=timestamp,
            ))
            self.remaining_pct = 0.0

        self._finalize(timestamp)
        return True

    def apply_abandoned(self, timestamp: datetime | None = None) -> bool:
        """Close position as abandoned (timeout). Closes at entry price (0% PnL)."""
        if self.is_closed:
            return False

        if self.remaining_pct > 0.01:
            pnl = self._calc_pnl(self.entry_price, self.remaining_pct)
            self.closes.append(PositionClose(
                tp_level=None,
                close_type="abandoned",
                price=self.entry_price,
                size_pct=self.remaining_pct,
                pnl=pnl,
                timestamp=timestamp,
            ))
            self.remaining_pct = 0.0

        self._finalize(timestamp)
        return True

    def _close_partial(
        self,
        tp_level: int,
        close_type: str,
        price: float,
        timestamp: datetime | None,
    ) -> None:
        """Close a portion of the position at a given price."""
        exit_pct = self.tp_exit_pcts[tp_level - 1]
        actual_pct = min(exit_pct, self.remaining_pct)
        if actual_pct <= 0.01:
            return

        pnl = self._calc_pnl(price, actual_pct)
        self.closes.append(PositionClose(
            tp_level=tp_level,
            close_type=close_type,
            price=price,
            size_pct=actual_pct,
            pnl=pnl,
            timestamp=timestamp,
        ))
        self.remaining_pct -= actual_pct

    def _calc_pnl(self, exit_price: float, size_pct: float) -> float:
        """Calculate PnL for a portion of the position (LONG only), net of fees.

        With leverage: PnL and fees are computed on the notional (margin * leverage).
        Loss is capped at the margin (can't lose more than allocated capital).
        """
        margin = self.allocated_capital * (size_pct / 100.0)
        notional = margin * self.leverage
        price_change_pct = (exit_price - self.entry_price) / self.entry_price
        gross_pnl = notional * price_change_pct
        # Cap loss at margin (no negative equity beyond margin)
        gross_pnl = max(gross_pnl, -margin)
        if self.trading_fee_pct == 0.0:
            return gross_pnl
        fee_rate = self.trading_fee_pct / 100.0
        entry_fee = notional * fee_rate
        exit_fee = notional * (1.0 + price_change_pct) * fee_rate
        net_pnl = gross_pnl - entry_fee - exit_fee
        # Cap total loss at margin
        return max(net_pnl, -margin)

    def _finalize(self, timestamp: datetime | None) -> None:
        self.is_closed = True
        self.close_timestamp = timestamp
