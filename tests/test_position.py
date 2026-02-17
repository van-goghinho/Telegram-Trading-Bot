"""Tests for Position tracking and PnL calculation."""

from datetime import datetime, timezone

import pytest

from src.backtest.position import Position


def _make_position(**kwargs) -> Position:
    defaults = {
        "signal_message_id": 1,
        "pair": "BTCUSDT",
        "entry_price": 50000.0,
        "targets": [51000.0, 52000.0, 54000.0, 58000.0],
        "stop_loss": 48000.0,
        "allocated_capital": 1000.0,
        "open_timestamp": datetime(2024, 1, 1, tzinfo=timezone.utc),
        "tp_exit_pcts": [25.0, 25.0, 25.0, 25.0],
    }
    defaults.update(kwargs)
    return Position(**defaults)


class TestPositionTP:
    def test_tp1_only(self):
        pos = _make_position()
        ts = datetime(2024, 1, 1, 1, tzinfo=timezone.utc)
        assert pos.apply_tp(1, ts) is True
        assert 1 in pos.tps_hit
        assert not pos.is_closed
        assert pos.remaining_pct == pytest.approx(75.0)
        # PnL: 25% of 1000 * (51000-50000)/50000 = 250 * 0.02 = 5.0
        assert pos.total_pnl == pytest.approx(5.0)

    def test_tp1_to_tp4_full(self):
        pos = _make_position()
        for i in range(1, 5):
            pos.apply_tp(i)
        assert pos.is_closed
        assert pos.remaining_pct == pytest.approx(0.0)
        # TP1: 250 * 2% = 5.0
        # TP2: 250 * 4% = 10.0
        # TP3: 250 * 8% = 20.0
        # TP4: 250 * 16% = 40.0
        assert pos.total_pnl == pytest.approx(75.0)
        assert pos.exit_reason == "TP4"

    def test_tp_skip_levels(self):
        """TP3 hit directly should imply TP1 and TP2."""
        pos = _make_position()
        pos.apply_tp(3)
        assert pos.tps_hit == {1, 2, 3}
        assert pos.remaining_pct == pytest.approx(25.0)
        assert len(pos.closes) == 3

    def test_tp_idempotent(self):
        pos = _make_position()
        pos.apply_tp(1)
        pnl_after_first = pos.total_pnl
        assert pos.apply_tp(1) is False  # No change
        assert pos.total_pnl == pytest.approx(pnl_after_first)

    def test_tp_after_sl_rejected(self):
        pos = _make_position()
        pos.apply_sl()
        assert pos.apply_tp(1) is False


class TestPositionSL:
    def test_sl_direct(self):
        pos = _make_position()
        pos.apply_sl()
        assert pos.is_closed
        assert pos.sl_hit is True
        # PnL: 100% of 1000 * (48000-50000)/50000 = 1000 * -0.04 = -40.0
        assert pos.total_pnl == pytest.approx(-40.0)
        assert pos.exit_reason == "SL"

    def test_sl_after_tp1_tp2(self):
        pos = _make_position()
        pos.apply_tp(1)
        pos.apply_tp(2)
        # Remaining: 50%
        pos.apply_sl()
        assert pos.is_closed
        # TP1: 250 * 2% = 5.0
        # TP2: 250 * 4% = 10.0
        # SL on remaining 50%: 500 * -4% = -20.0
        assert pos.total_pnl == pytest.approx(5.0 + 10.0 - 20.0)
        assert pos.exit_reason == "TP2+SL"


class TestPositionAbandoned:
    def test_abandoned_zero_pnl(self):
        pos = _make_position()
        pos.apply_abandoned()
        assert pos.is_closed
        assert pos.total_pnl == pytest.approx(0.0)
        assert pos.exit_reason == "ABANDONED"

    def test_abandoned_after_tp1(self):
        pos = _make_position()
        pos.apply_tp(1)
        pos.apply_abandoned()
        assert pos.is_closed
        # TP1 PnL kept, rest at 0
        assert pos.total_pnl == pytest.approx(5.0)


class TestPositionFees:
    def test_zero_fee_same_as_before(self):
        """fee=0 should give identical results to original behavior."""
        pos = _make_position(trading_fee_pct=0.0)
        pos.apply_tp(1)
        assert pos.total_pnl == pytest.approx(5.0)

    def test_fee_on_tp(self):
        """Fee of 0.1% on a TP1 close."""
        pos = _make_position(trading_fee_pct=0.1)
        pos.apply_tp(1)
        # position_value = 1000 * 25/100 = 250
        # price_change_pct = (51000-50000)/50000 = 0.02
        # gross_pnl = 250 * 0.02 = 5.0
        # entry_fee = 250 * 0.001 = 0.25
        # exit_fee = 250 * 1.02 * 0.001 = 0.255
        # net_pnl = 5.0 - 0.25 - 0.255 = 4.495
        assert pos.total_pnl == pytest.approx(4.495)

    def test_fee_on_sl(self):
        """Fee of 0.1% on a full SL close."""
        pos = _make_position(trading_fee_pct=0.1)
        pos.apply_sl()
        # position_value = 1000 * 100/100 = 1000
        # price_change_pct = (48000-50000)/50000 = -0.04
        # gross_pnl = 1000 * -0.04 = -40.0
        # entry_fee = 1000 * 0.001 = 1.0
        # exit_fee = 1000 * 0.96 * 0.001 = 0.96
        # net_pnl = -40.0 - 1.0 - 0.96 = -41.96
        assert pos.total_pnl == pytest.approx(-41.96)

    def test_fee_on_abandoned(self):
        """Abandoned with fees should have negative PnL (fees still apply)."""
        pos = _make_position(trading_fee_pct=0.1)
        pos.apply_abandoned()
        # position_value = 1000, price_change = 0
        # entry_fee = 1000 * 0.001 = 1.0
        # exit_fee = 1000 * 1.0 * 0.001 = 1.0
        # net_pnl = 0 - 1.0 - 1.0 = -2.0
        assert pos.total_pnl == pytest.approx(-2.0)


class TestPositionLeverage:
    def test_leverage_1x_same_as_default(self):
        """leverage=1 should give identical results to no leverage."""
        pos = _make_position(leverage=1)
        pos.apply_tp(1)
        assert pos.total_pnl == pytest.approx(5.0)

    def test_leverage_2x_doubles_pnl(self):
        """2x leverage doubles the gross PnL on TP."""
        pos = _make_position(leverage=2)
        pos.apply_tp(1)
        # margin=250, notional=500, price_change=2% → gross=10.0
        assert pos.total_pnl == pytest.approx(10.0)

    def test_leverage_2x_doubles_loss(self):
        """2x leverage doubles the SL loss."""
        pos = _make_position(leverage=2)
        pos.apply_sl()
        # margin=1000, notional=2000, price_change=-4% → gross=-80
        # But capped at -margin=-1000? No, -80 > -1000, so no cap.
        assert pos.total_pnl == pytest.approx(-80.0)

    def test_leverage_loss_capped_at_margin(self):
        """Loss can never exceed margin (allocated capital)."""
        # entry=50000, SL=48000 → -4%, with 50x leverage → -200% → capped at -100%
        pos = _make_position(leverage=50)
        pos.apply_sl()
        # margin=1000, notional=50000, price_change=-4% → gross=-2000, capped to -1000
        assert pos.total_pnl == pytest.approx(-1000.0)

    def test_leverage_with_fees_on_notional(self):
        """Fees apply on notional, not margin."""
        pos = _make_position(leverage=5, trading_fee_pct=0.1)
        pos.apply_tp(1)
        # margin=250, notional=1250, price_change=2%
        # gross = 1250 * 0.02 = 25.0
        # entry_fee = 1250 * 0.001 = 1.25
        # exit_fee = 1250 * 1.02 * 0.001 = 1.275
        # net = 25.0 - 1.25 - 1.275 = 22.475
        assert pos.total_pnl == pytest.approx(22.475)

    def test_liquidation_price_1x(self):
        """At 1x leverage, liquidation price is 0 (impossible)."""
        pos = _make_position(leverage=1)
        assert pos.liquidation_price == 0.0

    def test_liquidation_price_10x(self):
        """At 10x, liq price = entry * (1 - 1/10) = entry * 0.9."""
        pos = _make_position(leverage=10)
        assert pos.liquidation_price == pytest.approx(45000.0)

    def test_liquidation_price_2x(self):
        pos = _make_position(leverage=2)
        assert pos.liquidation_price == pytest.approx(25000.0)

    def test_apply_liquidation(self):
        """Liquidation loses 100% of remaining margin."""
        pos = _make_position(leverage=10)
        pos.apply_liquidation()
        assert pos.is_closed
        assert pos.liquidated is True
        assert pos.total_pnl == pytest.approx(-1000.0)
        assert pos.exit_reason == "LIQUIDATED"

    def test_liquidation_after_tp1(self):
        """Partial TP then liquidation: keep TP PnL, lose remaining margin."""
        pos = _make_position(leverage=10)
        pos.apply_tp(1)
        # TP1 PnL: margin=250, notional=2500, change=2% → 50.0
        tp1_pnl = 250 * 10 * 0.02
        pos.apply_liquidation()
        assert pos.is_closed
        assert pos.exit_reason == "TP1+LIQ"
        # Remaining 75% margin = 750, lost entirely
        assert pos.total_pnl == pytest.approx(tp1_pnl - 750.0)

    def test_liquidation_idempotent(self):
        pos = _make_position(leverage=10)
        pos.apply_liquidation()
        assert pos.apply_liquidation() is False


class TestPositionROI:
    def test_roi_calculation(self):
        pos = _make_position()
        pos.apply_tp(1)
        pos.apply_sl()
        # PnL = 5.0 - 30.0 = -25.0 (75% * 1000 * -4%)
        expected_pnl = 5.0 + (750.0 * -0.04)
        assert pos.roi_pct == pytest.approx(expected_pnl / 1000.0 * 100)
