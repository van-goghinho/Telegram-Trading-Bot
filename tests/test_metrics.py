"""Tests for metrics calculation."""

from datetime import datetime, timezone

import pytest

from src.analysis.metrics import calculate_metrics
from src.backtest.portfolio import Portfolio
from src.backtest.position import Position
from src.config import BacktestConfig


def _ts(day=1, hour=0):
    return datetime(2024, 1, day, hour, tzinfo=timezone.utc)


def _make_portfolio_with_trades() -> Portfolio:
    """Create a portfolio with a known set of closed trades."""
    cfg = BacktestConfig(initial_capital=10000, allocation_pct=1.0)
    portfolio = Portfolio(config=cfg)

    # Trade 1: TP4 (full win)
    pos1 = portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts(1))
    for i in range(1, 5):
        pos1.apply_tp(i, _ts(1, i))
    portfolio.close_position(pos1, _ts(1, 4), "tp")

    # Trade 2: SL (full loss)
    pos2 = portfolio.open_position(2, "ETHUSDT", 2000, [2050, 2100, 2200, 2400], 1900, _ts(2))
    pos2.apply_sl(_ts(2, 1))
    portfolio.close_position(pos2, _ts(2, 1), "sl")

    # Trade 3: TP1+SL (mixed)
    pos3 = portfolio.open_position(3, "SOLUSDT", 100, [103, 106, 112, 120], 95, _ts(3))
    pos3.apply_tp(1, _ts(3, 1))
    pos3.apply_sl(_ts(3, 2))
    portfolio.close_position(pos3, _ts(3, 2), "sl")

    return portfolio


class TestMetrics:
    def test_basic_counts(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.total_trades == 3
        assert m.total_wins == 1  # TP4 only
        assert m.total_losses == 2  # SL and TP1+SL (net negative: +3% on 25% vs -5% on 75%)
        assert m.win_rate > 0

    def test_tp_distribution(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.tp4_count == 1
        assert m.sl_only_count == 1

    def test_pnl_metrics(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.total_pnl != 0
        assert m.profit_factor > 0
        assert m.expectancy != 0
        assert m.avg_win > 0
        assert m.avg_loss < 0

    def test_capital_metrics(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.initial_capital == 10000
        assert m.final_capital > 0
        assert m.roi_pct != 0

    def test_streaks(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.max_win_streak >= 1
        assert m.max_loss_streak >= 1

    def test_pair_stats(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert len(m.top_pairs) > 0
        assert len(m.bottom_pairs) > 0

    def test_monthly_returns(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert "2024-01" in m.monthly_returns

    def test_duration(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        assert m.avg_duration_hours > 0

    def test_empty_portfolio(self):
        portfolio = Portfolio(config=BacktestConfig())
        m = calculate_metrics(portfolio, 10000)
        assert m.total_trades == 0
        assert m.final_capital == 10000

    def test_str_output(self):
        portfolio = _make_portfolio_with_trades()
        m = calculate_metrics(portfolio, 10000)
        output = str(m)
        assert "PERFORMANCE METRICS" in output
        assert "Win rate" in output
