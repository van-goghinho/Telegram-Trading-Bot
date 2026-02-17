"""Performance metrics calculation from backtest results."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from src.backtest.portfolio import EquitySnapshot, Portfolio
from src.backtest.position import Position


@dataclass
class PerformanceMetrics:
    """Complete performance metrics for a backtest run."""

    # Basic
    total_trades: int = 0
    total_wins: int = 0
    total_losses: int = 0
    total_neutral: int = 0
    win_rate: float = 0.0
    loss_rate: float = 0.0

    # TP distribution
    tp1_count: int = 0
    tp2_count: int = 0
    tp3_count: int = 0
    tp4_count: int = 0
    sl_only_count: int = 0
    abandoned_count: int = 0

    # PnL
    total_pnl: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    profit_factor: float = 0.0
    expectancy: float = 0.0

    # Risk
    max_drawdown_pct: float = 0.0
    max_drawdown_abs: float = 0.0
    max_drawdown_duration_hours: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    max_win_streak: int = 0
    max_loss_streak: int = 0

    # Capital
    initial_capital: float = 0.0
    final_capital: float = 0.0
    roi_pct: float = 0.0
    cagr: float = 0.0
    max_concurrent_positions: int = 0

    # Per-pair performance
    top_pairs: list[tuple[str, float, int]] = field(default_factory=list)  # (pair, pnl, count)
    bottom_pairs: list[tuple[str, float, int]] = field(default_factory=list)

    # Monthly returns
    monthly_returns: dict[str, float] = field(default_factory=dict)  # "2024-01" → pnl

    # Trade duration
    avg_duration_hours: float = 0.0
    median_duration_hours: float = 0.0

    def __str__(self) -> str:
        lines = [
            "=" * 65,
            "PERFORMANCE METRICS",
            "=" * 65,
            "",
            "--- Basic ---",
            f"  Total trades:        {self.total_trades}",
            f"  Wins / Losses:       {self.total_wins} / {self.total_losses} (neutral: {self.total_neutral})",
            f"  Win rate:            {self.win_rate:.1f}%",
            "",
            "--- TP Distribution ---",
            f"  TP1 only:            {self.tp1_count}",
            f"  TP2:                 {self.tp2_count}",
            f"  TP3:                 {self.tp3_count}",
            f"  TP4 (full):          {self.tp4_count}",
            f"  SL only:             {self.sl_only_count}",
            f"  Abandoned:           {self.abandoned_count}",
            "",
            "--- PnL ---",
            f"  Total PnL:           {self.total_pnl:+.2f} USDT",
            f"  Avg win:             {self.avg_win:+.4f} USDT",
            f"  Avg loss:            {self.avg_loss:+.4f} USDT",
            f"  Largest win:         {self.largest_win:+.4f} USDT",
            f"  Largest loss:        {self.largest_loss:+.4f} USDT",
            f"  Profit factor:       {self.profit_factor:.2f}",
            f"  Expectancy:          {self.expectancy:+.4f} USDT/trade",
            "",
            "--- Risk ---",
            f"  Max drawdown:        {self.max_drawdown_pct:.2f}% ({self.max_drawdown_abs:+.2f} USDT)",
            f"  Max DD duration:     {self.max_drawdown_duration_hours:.0f}h",
            f"  Sharpe ratio:        {self.sharpe_ratio:.2f}",
            f"  Sortino ratio:       {self.sortino_ratio:.2f}",
            f"  Calmar ratio:        {self.calmar_ratio:.2f}",
            f"  Max win streak:      {self.max_win_streak}",
            f"  Max loss streak:     {self.max_loss_streak}",
            "",
            "--- Capital ---",
            f"  Initial:             {self.initial_capital:.2f} USDT",
            f"  Final:               {self.final_capital:.2f} USDT",
            f"  ROI:                 {self.roi_pct:+.2f}%",
            f"  CAGR:                {self.cagr:+.2f}%",
            f"  Max concurrent pos:  {self.max_concurrent_positions}",
            "",
            "--- Duration ---",
            f"  Avg trade duration:  {self.avg_duration_hours:.1f}h",
            f"  Median duration:     {self.median_duration_hours:.1f}h",
            "",
            "--- Top 5 Pairs ---",
        ]
        for pair, pnl, count in self.top_pairs[:5]:
            lines.append(f"  {pair:20s} {pnl:+.4f} USDT ({count} trades)")
        lines.append("")
        lines.append("--- Bottom 5 Pairs ---")
        for pair, pnl, count in self.bottom_pairs[:5]:
            lines.append(f"  {pair:20s} {pnl:+.4f} USDT ({count} trades)")
        lines.append("")
        lines.append("--- Monthly Returns ---")
        for month, ret in sorted(self.monthly_returns.items()):
            lines.append(f"  {month}: {ret:+.2f} USDT")
        lines.append("=" * 65)
        return "\n".join(lines)


def calculate_metrics(
    portfolio: Portfolio,
    initial_capital: float,
) -> PerformanceMetrics:
    """Calculate comprehensive performance metrics from backtest results."""
    m = PerformanceMetrics()
    positions = portfolio.closed_positions
    equity_curve = portfolio.equity_curve

    if not positions:
        m.initial_capital = initial_capital
        m.final_capital = initial_capital
        return m

    # --- Basic ---
    m.total_trades = len(positions)
    m.total_wins = sum(1 for p in positions if p.total_pnl > 0)
    m.total_losses = sum(1 for p in positions if p.total_pnl < 0)
    m.total_neutral = m.total_trades - m.total_wins - m.total_losses
    m.win_rate = (m.total_wins / m.total_trades) * 100
    m.loss_rate = (m.total_losses / m.total_trades) * 100

    # --- TP Distribution ---
    for p in positions:
        reason = p.exit_reason
        if reason == "ABANDONED":
            m.abandoned_count += 1
        elif reason == "SL":
            m.sl_only_count += 1
        elif "TP4" in reason:
            m.tp4_count += 1
        elif "TP3" in reason:
            m.tp3_count += 1
        elif "TP2" in reason:
            m.tp2_count += 1
        elif "TP1" in reason:
            m.tp1_count += 1

    # --- PnL ---
    pnls = [p.total_pnl for p in positions]
    m.total_pnl = sum(pnls)

    win_pnls = [pnl for pnl in pnls if pnl > 0]
    loss_pnls = [pnl for pnl in pnls if pnl < 0]

    m.avg_win = sum(win_pnls) / len(win_pnls) if win_pnls else 0.0
    m.avg_loss = sum(loss_pnls) / len(loss_pnls) if loss_pnls else 0.0
    m.largest_win = max(win_pnls) if win_pnls else 0.0
    m.largest_loss = min(loss_pnls) if loss_pnls else 0.0

    total_wins_amt = sum(win_pnls) if win_pnls else 0.0
    total_losses_amt = abs(sum(loss_pnls)) if loss_pnls else 0.0
    m.profit_factor = total_wins_amt / total_losses_amt if total_losses_amt > 0 else float("inf")
    m.expectancy = m.total_pnl / m.total_trades

    # --- Capital ---
    m.initial_capital = initial_capital
    m.final_capital = portfolio.total_capital
    m.roi_pct = (m.total_pnl / initial_capital) * 100

    # CAGR
    if equity_curve and len(equity_curve) >= 2:
        first_ts = equity_curve[0].timestamp
        last_ts = equity_curve[-1].timestamp
        years = (last_ts - first_ts).total_seconds() / (365.25 * 86400)
        if years > 0 and m.final_capital > 0:
            m.cagr = ((m.final_capital / initial_capital) ** (1 / years) - 1) * 100

    # Max concurrent positions
    m.max_concurrent_positions = max(
        (s.open_positions for s in equity_curve), default=0
    )

    # --- Risk: Drawdown ---
    _compute_drawdown(m, equity_curve)

    # --- Risk: Sharpe, Sortino, Calmar ---
    _compute_ratios(m, positions, equity_curve, initial_capital)

    # --- Risk: Streaks ---
    _compute_streaks(m, positions)

    # --- Per-pair ---
    _compute_pair_stats(m, positions)

    # --- Monthly returns ---
    _compute_monthly(m, positions)

    # --- Duration ---
    _compute_duration(m, positions)

    return m


def _compute_drawdown(m: PerformanceMetrics, equity_curve: list[EquitySnapshot]) -> None:
    """Compute max drawdown from equity curve."""
    if not equity_curve:
        return

    peak = equity_curve[0].total_capital
    max_dd_abs = 0.0
    max_dd_pct = 0.0
    dd_start = equity_curve[0].timestamp
    max_dd_duration = timedelta(0)
    current_dd_start: datetime | None = None

    for snap in equity_curve:
        if snap.total_capital >= peak:
            # New peak
            if current_dd_start is not None:
                duration = snap.timestamp - current_dd_start
                if duration > max_dd_duration:
                    max_dd_duration = duration
                current_dd_start = None
            peak = snap.total_capital
        else:
            if current_dd_start is None:
                current_dd_start = snap.timestamp
            dd = peak - snap.total_capital
            dd_pct = (dd / peak) * 100 if peak > 0 else 0
            if dd > max_dd_abs:
                max_dd_abs = dd
                max_dd_pct = dd_pct

    # If still in drawdown at end
    if current_dd_start is not None:
        duration = equity_curve[-1].timestamp - current_dd_start
        if duration > max_dd_duration:
            max_dd_duration = duration

    m.max_drawdown_abs = max_dd_abs
    m.max_drawdown_pct = max_dd_pct
    m.max_drawdown_duration_hours = max_dd_duration.total_seconds() / 3600


def _compute_ratios(
    m: PerformanceMetrics,
    positions: list[Position],
    equity_curve: list[EquitySnapshot],
    initial_capital: float,
) -> None:
    """Compute Sharpe, Sortino, and Calmar ratios."""
    if len(positions) < 2:
        return

    # Use per-trade returns for Sharpe/Sortino
    returns = [p.total_pnl / p.allocated_capital for p in positions if p.allocated_capital > 0]
    if len(returns) < 2:
        return

    mean_return = sum(returns) / len(returns)
    variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
    std_dev = math.sqrt(variance) if variance > 0 else 0

    # Sharpe (assuming 0 risk-free rate for simplicity)
    m.sharpe_ratio = (mean_return / std_dev) * math.sqrt(252) if std_dev > 0 else 0.0

    # Sortino (downside deviation only)
    negative_returns = [r for r in returns if r < 0]
    if negative_returns:
        downside_var = sum(r ** 2 for r in negative_returns) / len(returns)
        downside_dev = math.sqrt(downside_var)
        m.sortino_ratio = (mean_return / downside_dev) * math.sqrt(252) if downside_dev > 0 else 0.0

    # Calmar
    if m.max_drawdown_pct > 0 and m.cagr != 0:
        m.calmar_ratio = m.cagr / m.max_drawdown_pct


def _compute_streaks(m: PerformanceMetrics, positions: list[Position]) -> None:
    """Compute max win/loss streaks."""
    # Sort by close timestamp for chronological order
    sorted_pos = sorted(
        [p for p in positions if p.close_timestamp],
        key=lambda p: p.close_timestamp,
    )

    win_streak = 0
    loss_streak = 0
    for p in sorted_pos:
        if p.total_pnl > 0:
            win_streak += 1
            loss_streak = 0
            m.max_win_streak = max(m.max_win_streak, win_streak)
        elif p.total_pnl < 0:
            loss_streak += 1
            win_streak = 0
            m.max_loss_streak = max(m.max_loss_streak, loss_streak)
        else:
            win_streak = 0
            loss_streak = 0


def _compute_pair_stats(m: PerformanceMetrics, positions: list[Position]) -> None:
    """Compute per-pair PnL and ranking."""
    pair_pnl: dict[str, float] = {}
    pair_count: dict[str, int] = {}

    for p in positions:
        pair_pnl[p.pair] = pair_pnl.get(p.pair, 0.0) + p.total_pnl
        pair_count[p.pair] = pair_count.get(p.pair, 0) + 1

    sorted_pairs = sorted(pair_pnl.items(), key=lambda x: x[1], reverse=True)
    m.top_pairs = [(pair, pnl, pair_count[pair]) for pair, pnl in sorted_pairs[:10]]
    m.bottom_pairs = [(pair, pnl, pair_count[pair]) for pair, pnl in sorted_pairs[-10:]]


def _compute_monthly(m: PerformanceMetrics, positions: list[Position]) -> None:
    """Compute monthly PnL."""
    for p in positions:
        ts = p.close_timestamp or p.open_timestamp
        month_key = ts.strftime("%Y-%m")
        m.monthly_returns[month_key] = m.monthly_returns.get(month_key, 0.0) + p.total_pnl


def _compute_duration(m: PerformanceMetrics, positions: list[Position]) -> None:
    """Compute trade duration statistics."""
    durations = []
    for p in positions:
        if p.close_timestamp and p.open_timestamp:
            hours = (p.close_timestamp - p.open_timestamp).total_seconds() / 3600
            durations.append(hours)

    if durations:
        m.avg_duration_hours = sum(durations) / len(durations)
        sorted_d = sorted(durations)
        mid = len(sorted_d) // 2
        m.median_duration_hours = (
            sorted_d[mid]
            if len(sorted_d) % 2 == 1
            else (sorted_d[mid - 1] + sorted_d[mid]) / 2
        )
