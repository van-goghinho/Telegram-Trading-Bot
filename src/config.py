"""Backtest configuration parameters."""

from dataclasses import dataclass, field


@dataclass
class BacktestConfig:
    """All configurable parameters for a backtest run."""

    # Capital
    initial_capital: float = 10_000
    allocation_pct: float = 1.0  # % of available capital per trade

    # TP exit strategy: % of ORIGINAL position closed at each TP level
    tp_exit_pcts: list[float] = field(default_factory=lambda: [25.0, 25.0, 25.0, 25.0])

    # Stop loss
    use_sl1_only: bool = True

    # Position management
    ignore_duplicates: bool = True  # Skip signal if pair already has an open position
    max_open_positions: int = 0  # 0 = unlimited, capital is the real constraint
    min_capital_pct: float = 1.0  # Minimum available capital % to open a trade

    # Abandoned trades
    abandoned_timeout_days: int = 30

    # Dynamic allocation: scales allocation_pct between min and max based on equity
    # When enabled, allocation_pct is ignored; uses alloc_min_pct at max drawdown, alloc_max_pct at HWM
    dynamic_allocation: bool = False
    alloc_min_pct: float = 1.5  # Allocation % when in max drawdown
    alloc_max_pct: float = 2.0  # Allocation % when at or above high-water mark

    # Leverage
    leverage: int = 1  # 1 = spot/no leverage, >1 = margin/futures

    # Trading fees
    trading_fee_pct: float = 0.0  # Taker fee in %, applied on entry and exit notional (e.g. 0.06 = 0.06%)

    # Filters
    min_entry_price: float = 0.0  # Skip signals with entry <= this
    skip_invalid_prices: bool = True  # Skip signals where entry >= TP1 or entry <= SL1
