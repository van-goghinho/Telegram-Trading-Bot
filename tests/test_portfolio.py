"""Tests for Portfolio management."""

from datetime import datetime, timezone

import pytest

from src.backtest.portfolio import Portfolio
from src.config import BacktestConfig


def _ts(hour=0):
    return datetime(2024, 1, 1, hour, tzinfo=timezone.utc)


class TestPortfolioOpen:
    def test_open_position(self):
        portfolio = Portfolio(config=BacktestConfig(initial_capital=10000, allocation_pct=1.0))
        pos = portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())
        assert pos is not None
        assert pos.allocated_capital == pytest.approx(100.0)  # 1% of 10000
        assert portfolio.available_capital == pytest.approx(9900.0)
        assert portfolio.engaged_capital == pytest.approx(100.0)
        assert portfolio.signals_opened == 1

    def test_duplicate_pair_rejected(self):
        cfg = BacktestConfig(initial_capital=10000, ignore_duplicates=True)
        portfolio = Portfolio(config=cfg)
        portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())
        pos2 = portfolio.open_position(2, "BTCUSDT", 50500, [51500, 52500, 54500, 58500], 48500, _ts(1))
        assert pos2 is None
        assert portfolio.signals_ignored_duplicate == 1

    def test_duplicate_allowed(self):
        cfg = BacktestConfig(initial_capital=10000, ignore_duplicates=False)
        portfolio = Portfolio(config=cfg)
        portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())
        pos2 = portfolio.open_position(2, "BTCUSDT", 50500, [51500, 52500, 54500, 58500], 48500, _ts(1))
        assert pos2 is not None

    def test_invalid_prices_skipped(self):
        cfg = BacktestConfig(initial_capital=10000, skip_invalid_prices=True)
        portfolio = Portfolio(config=cfg)
        # entry >= TP1
        pos = portfolio.open_position(1, "BTCUSDT", 51000, [51000, 52000, 54000, 58000], 48000, _ts())
        assert pos is None
        assert portfolio.signals_ignored_invalid == 1

    def test_max_positions_unlimited(self):
        cfg = BacktestConfig(initial_capital=100000, allocation_pct=0.1, max_open_positions=0)
        portfolio = Portfolio(config=cfg)
        for i in range(100):
            portfolio.open_position(i, f"P{i}USDT", 100, [101, 102, 103, 104], 99, _ts())
        assert len(portfolio.positions) == 100

    def test_max_positions_respected(self):
        cfg = BacktestConfig(initial_capital=100000, allocation_pct=0.1, max_open_positions=2)
        cfg.max_open_positions = 2
        portfolio = Portfolio(config=cfg)
        portfolio.open_position(1, "AAUSDT", 100, [101, 102, 103, 104], 99, _ts())
        portfolio.open_position(2, "BBUSDT", 100, [101, 102, 103, 104], 99, _ts())
        pos3 = portfolio.open_position(3, "CCUSDT", 100, [101, 102, 103, 104], 99, _ts())
        assert pos3 is None
        assert portfolio.signals_ignored_max_positions == 1


class TestPortfolioClose:
    def test_close_returns_capital(self):
        portfolio = Portfolio(config=BacktestConfig(initial_capital=10000, allocation_pct=1.0))
        pos = portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())

        # Apply TP1 then SL
        pos.apply_tp(1, _ts(1))
        pos.apply_sl(_ts(2))
        portfolio.close_position(pos, _ts(2), "sl")

        assert len(portfolio.positions) == 0
        assert "BTCUSDT" not in portfolio.pair_positions
        assert portfolio.engaged_capital == pytest.approx(0.0)
        expected_pnl = pos.total_pnl
        assert portfolio.available_capital == pytest.approx(10000 + expected_pnl)

    def test_equity_curve_recorded(self):
        portfolio = Portfolio(config=BacktestConfig(initial_capital=10000))
        portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())
        # Open creates 1 snapshot
        assert len(portfolio.equity_curve) == 1
        assert portfolio.equity_curve[0].open_positions == 1

    def test_pair_freed_after_close(self):
        """After closing a position, the same pair can be opened again."""
        portfolio = Portfolio(config=BacktestConfig(initial_capital=10000, ignore_duplicates=True))
        pos = portfolio.open_position(1, "BTCUSDT", 50000, [51000, 52000, 54000, 58000], 48000, _ts())
        pos.apply_sl(_ts(1))
        portfolio.close_position(pos, _ts(1), "sl")

        pos2 = portfolio.open_position(2, "BTCUSDT", 49000, [50000, 51000, 53000, 57000], 47000, _ts(2))
        assert pos2 is not None
