"""Tests for the backtest engine."""

import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from src.backtest.engine import run_backtest
from src.config import BacktestConfig
from src.parser.pipeline import run_pipeline

DATA_PATH = Path("/home/debian/Telegram-Trading-Bot/data/output/parsed.db")


def _make_test_db(signals, tp_updates=None, sl_updates=None):
    """Create a minimal SQLite DB with test data."""
    db_path = tempfile.mktemp(suffix=".db")
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE signals (
            message_id INTEGER PRIMARY KEY, pair TEXT, timestamp TEXT,
            entry REAL, target_1 REAL, target_2 REAL, target_3 REAL, target_4 REAL,
            stop_loss_1 REAL, version TEXT DEFAULT 'v1'
        );
        CREATE TABLE tp_updates (
            message_id INTEGER PRIMARY KEY, reply_to_message_id INTEGER,
            timestamp TEXT, pair TEXT, targets_hit TEXT, target_prices TEXT
        );
        CREATE TABLE sl_updates (
            message_id INTEGER PRIMARY KEY, reply_to_message_id INTEGER,
            timestamp TEXT, pair TEXT, stop_loss_number INTEGER, stop_loss_price REAL
        );
    """)
    for s in signals:
        conn.execute(
            "INSERT INTO signals (message_id, pair, timestamp, entry, target_1, target_2, target_3, target_4, stop_loss_1) VALUES (?,?,?,?,?,?,?,?,?)",
            s,
        )
    for tp in (tp_updates or []):
        conn.execute(
            "INSERT INTO tp_updates (message_id, reply_to_message_id, timestamp, pair, targets_hit, target_prices) VALUES (?,?,?,?,?,?)",
            tp,
        )
    for sl in (sl_updates or []):
        conn.execute(
            "INSERT INTO sl_updates (message_id, reply_to_message_id, timestamp, pair, stop_loss_number, stop_loss_price) VALUES (?,?,?,?,?,?)",
            sl,
        )
    conn.commit()
    conn.close()
    return db_path


class TestEngineUnit:
    def test_single_signal_tp4(self):
        """Signal hits all 4 TPs → full profit."""
        db = _make_test_db(
            signals=[
                (1, "BTCUSDT", "2024-01-01T00:00:00+00:00", 50000, 51000, 52000, 54000, 58000, 48000),
            ],
            tp_updates=[
                (10, 1, "2024-01-01T01:00:00+00:00", "BTCUSDT", "[1,2]", "{}"),
                (11, 1, "2024-01-01T02:00:00+00:00", "BTCUSDT", "[3,4]", "{}"),
            ],
        )
        config = BacktestConfig(initial_capital=10000, allocation_pct=1.0)
        result, portfolio = run_backtest(db, config)

        assert result.positions_opened == 1
        assert result.positions_closed_tp == 1
        assert result.positions_abandoned == 0
        assert result.final_capital > result.initial_capital

    def test_single_signal_sl(self):
        """Signal hits SL directly → loss."""
        db = _make_test_db(
            signals=[
                (1, "BTCUSDT", "2024-01-01T00:00:00+00:00", 50000, 51000, 52000, 54000, 58000, 48000),
            ],
            sl_updates=[
                (10, 1, "2024-01-01T01:00:00+00:00", "BTCUSDT", 1, 48000),
            ],
        )
        config = BacktestConfig(initial_capital=10000, allocation_pct=1.0)
        result, portfolio = run_backtest(db, config)

        assert result.positions_opened == 1
        assert result.positions_closed_sl == 1
        assert result.final_capital < result.initial_capital
        # PnL = 100 * (48000-50000)/50000 = -4.0
        assert result.total_pnl == pytest.approx(-4.0)

    def test_duplicate_pair_ignored(self):
        """Second signal on same pair ignored while first is active."""
        db = _make_test_db(
            signals=[
                (1, "BTCUSDT", "2024-01-01T00:00:00+00:00", 50000, 51000, 52000, 54000, 58000, 48000),
                (2, "BTCUSDT", "2024-01-01T00:30:00+00:00", 50500, 51500, 52500, 54500, 58500, 48500),
            ],
        )
        config = BacktestConfig(initial_capital=10000, ignore_duplicates=True)
        result, portfolio = run_backtest(db, config)

        assert result.positions_opened == 1
        assert result.signals_ignored_duplicate == 1

    def test_mixed_tp_sl(self):
        """Signal hits TP1+TP2 then SL."""
        db = _make_test_db(
            signals=[
                (1, "ETHUSDT", "2024-01-01T00:00:00+00:00", 2000, 2050, 2100, 2200, 2400, 1900),
            ],
            tp_updates=[
                (10, 1, "2024-01-01T01:00:00+00:00", "ETHUSDT", "[1,2]", "{}"),
            ],
            sl_updates=[
                (11, 1, "2024-01-01T02:00:00+00:00", "ETHUSDT", 1, 1900),
            ],
        )
        config = BacktestConfig(initial_capital=10000, allocation_pct=1.0)
        result, portfolio = run_backtest(db, config)

        assert result.positions_opened == 1
        assert result.positions_closed_mixed == 1
        assert len(portfolio.closed_positions) == 1
        pos = portfolio.closed_positions[0]
        assert pos.exit_reason == "TP2+SL"

    def test_multiple_pairs(self):
        """Multiple signals on different pairs run independently."""
        db = _make_test_db(
            signals=[
                (1, "BTCUSDT", "2024-01-01T00:00:00+00:00", 50000, 51000, 52000, 54000, 58000, 48000),
                (2, "ETHUSDT", "2024-01-01T00:00:00+00:00", 2000, 2050, 2100, 2200, 2400, 1900),
            ],
            tp_updates=[
                (10, 1, "2024-01-01T01:00:00+00:00", "BTCUSDT", "[1,2,3,4]", "{}"),
            ],
            sl_updates=[
                (11, 2, "2024-01-01T01:00:00+00:00", "ETHUSDT", 1, 1900),
            ],
        )
        result, portfolio = run_backtest(db, BacktestConfig(initial_capital=10000))

        assert result.positions_opened == 2
        assert result.positions_closed_tp == 1
        assert result.positions_closed_sl == 1

    def test_orphaned_update(self):
        """TP update with no matching signal is counted as orphaned."""
        db = _make_test_db(
            signals=[],
            tp_updates=[
                (10, 999, "2024-01-01T01:00:00+00:00", "BTCUSDT", "[1]", "{}"),
            ],
        )
        result, _ = run_backtest(db, BacktestConfig())
        assert result.updates_no_position == 1

    def test_invalid_prices_skipped(self):
        db = _make_test_db(
            signals=[
                # entry == TP1 → invalid
                (1, "USDCUSDT", "2024-01-01T00:00:00+00:00", 1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
            ],
        )
        result, _ = run_backtest(db, BacktestConfig(skip_invalid_prices=True))
        assert result.signals_ignored_invalid == 1
        assert result.positions_opened == 0


@pytest.mark.integration
class TestEngineIntegration:
    @pytest.mark.skipif(not DATA_PATH.exists(), reason="parsed.db not available")
    def test_full_backtest(self):
        """Run backtest on real parsed data."""
        config = BacktestConfig(
            initial_capital=10_000,
            allocation_pct=1.0,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
        )
        result, portfolio = run_backtest(str(DATA_PATH), config)
        print(result)

        assert result.positions_opened > 100
        assert result.final_capital > 0
        assert result.elapsed_seconds < 30
        assert len(portfolio.closed_positions) == result.positions_opened
        assert len(portfolio.equity_curve) > 0
        # Win rate should be reasonable
        wins = sum(1 for p in portfolio.closed_positions if p.total_pnl > 0)
        assert wins / len(portfolio.closed_positions) > 0.50
