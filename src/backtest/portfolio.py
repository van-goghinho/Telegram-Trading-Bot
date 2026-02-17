"""Portfolio management: capital allocation, position tracking, equity curve."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from src.backtest.position import Position
from src.config import BacktestConfig


@dataclass
class EquitySnapshot:
    """A point-in-time snapshot of portfolio state."""

    timestamp: datetime
    total_capital: float
    available_capital: float
    engaged_capital: float
    open_positions: int
    cumulative_pnl: float
    event_type: str  # "signal", "tp", "sl", "abandoned"


@dataclass
class Portfolio:
    """Manages capital and open positions for backtesting."""

    config: BacktestConfig
    available_capital: float = 0.0
    engaged_capital: float = 0.0
    cumulative_pnl: float = 0.0
    positions: dict[int, Position] = field(default_factory=dict)  # signal_msg_id → Position
    pair_positions: dict[str, int] = field(default_factory=dict)  # pair → signal_msg_id
    closed_positions: list[Position] = field(default_factory=list)
    equity_curve: list[EquitySnapshot] = field(default_factory=list)

    # Counters
    signals_opened: int = 0
    signals_ignored_duplicate: int = 0
    signals_ignored_capital: int = 0
    signals_ignored_max_positions: int = 0
    signals_ignored_invalid: int = 0

    # High-water mark for dynamic allocation
    high_water_mark: float = 0.0

    def __post_init__(self):
        if self.available_capital == 0.0:
            self.available_capital = self.config.initial_capital
        if self.high_water_mark == 0.0:
            self.high_water_mark = self.config.initial_capital

    @property
    def total_capital(self) -> float:
        return self.available_capital + self.engaged_capital

    @property
    def current_allocation_pct(self) -> float:
        """Compute current allocation % — dynamic or static."""
        if not self.config.dynamic_allocation:
            return self.config.allocation_pct

        # Dynamic: interpolate between alloc_min_pct (at max DD) and alloc_max_pct (at HWM)
        total = self.total_capital
        if total >= self.high_water_mark:
            return self.config.alloc_max_pct

        # How deep are we relative to HWM? dd_ratio = 0 at HWM, 1 at -100%
        dd_ratio = (self.high_water_mark - total) / self.high_water_mark
        # Clamp: beyond 10% drawdown → stay at min
        dd_ratio = min(dd_ratio / 0.10, 1.0)

        return self.config.alloc_max_pct - dd_ratio * (self.config.alloc_max_pct - self.config.alloc_min_pct)

    def can_open(self, pair: str, entry: float, tp1: float, sl1: float) -> tuple[bool, str]:
        """Check if a new position can be opened. Returns (ok, reason)."""
        # Invalid prices
        if self.config.skip_invalid_prices and (entry >= tp1 or entry <= sl1):
            return False, "invalid_prices"

        # Duplicate pair
        if self.config.ignore_duplicates and pair in self.pair_positions:
            return False, "duplicate"

        # Max positions (0 = unlimited)
        if self.config.max_open_positions > 0 and len(self.positions) >= self.config.max_open_positions:
            return False, "max_positions"

        # Capital check
        alloc_pct = self.current_allocation_pct
        alloc = self.available_capital * (alloc_pct / 100.0)
        min_required = self.config.initial_capital * (self.config.min_capital_pct / 100.0)
        if alloc < min_required * (alloc_pct / 100.0):
            return False, "insufficient_capital"
        if alloc <= 0:
            return False, "insufficient_capital"

        return True, "ok"

    def open_position(
        self,
        signal_message_id: int,
        pair: str,
        entry_price: float,
        targets: list[float],
        stop_loss: float,
        timestamp: datetime,
    ) -> Position | None:
        """Open a new position. Returns the Position or None if rejected."""
        ok, reason = self.can_open(pair, entry_price, targets[0], stop_loss)
        if not ok:
            if reason == "duplicate":
                self.signals_ignored_duplicate += 1
            elif reason == "max_positions":
                self.signals_ignored_max_positions += 1
            elif reason == "insufficient_capital":
                self.signals_ignored_capital += 1
            elif reason == "invalid_prices":
                self.signals_ignored_invalid += 1
            return None

        alloc_pct = self.current_allocation_pct
        alloc = self.available_capital * (alloc_pct / 100.0)

        pos = Position(
            signal_message_id=signal_message_id,
            pair=pair,
            entry_price=entry_price,
            targets=targets,
            stop_loss=stop_loss,
            allocated_capital=alloc,
            open_timestamp=timestamp,
            tp_exit_pcts=list(self.config.tp_exit_pcts),
            trading_fee_pct=self.config.trading_fee_pct,
            leverage=self.config.leverage,
        )

        self.available_capital -= alloc
        self.engaged_capital += alloc
        self.positions[signal_message_id] = pos
        self.pair_positions[pair] = signal_message_id
        self.signals_opened += 1

        self._snapshot(timestamp, "signal")
        return pos

    def close_position(self, pos: Position, timestamp: datetime, event_type: str) -> None:
        """Finalize a closed position: return capital + PnL to available."""
        if pos.signal_message_id not in self.positions:
            return

        pnl = pos.total_pnl
        self.available_capital += pos.allocated_capital + pnl
        self.engaged_capital -= pos.allocated_capital
        self.cumulative_pnl += pnl

        # Update high-water mark for dynamic allocation
        if self.total_capital > self.high_water_mark:
            self.high_water_mark = self.total_capital

        del self.positions[pos.signal_message_id]
        if pos.pair in self.pair_positions and self.pair_positions[pos.pair] == pos.signal_message_id:
            del self.pair_positions[pos.pair]

        self.closed_positions.append(pos)
        self._snapshot(timestamp, event_type)

    def get_position_by_signal(self, signal_message_id: int) -> Position | None:
        """Find an open position by its signal message ID."""
        return self.positions.get(signal_message_id)

    def get_open_positions(self) -> list[Position]:
        """Get all currently open positions."""
        return list(self.positions.values())

    def _snapshot(self, timestamp: datetime, event_type: str) -> None:
        self.equity_curve.append(EquitySnapshot(
            timestamp=timestamp,
            total_capital=self.total_capital,
            available_capital=self.available_capital,
            engaged_capital=self.engaged_capital,
            open_positions=len(self.positions),
            cumulative_pnl=self.cumulative_pnl,
            event_type=event_type,
        ))
