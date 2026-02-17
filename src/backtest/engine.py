"""Event-driven backtest engine: loads parsed data, simulates trading."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from src.backtest.portfolio import Portfolio
from src.config import BacktestConfig

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """A single event in the backtest timeline."""

    timestamp: datetime
    event_type: Literal["signal", "tp", "sl"]
    message_id: int
    # Signal fields
    pair: str | None = None
    entry: float | None = None
    targets: list[float] | None = None
    stop_loss: float | None = None
    # Update fields
    reply_to_message_id: int | None = None
    targets_hit: list[int] | None = None
    sl_number: int | None = None


@dataclass
class BacktestResult:
    """Summary of a backtest run."""

    config: BacktestConfig
    elapsed_seconds: float = 0.0

    # Event counts
    total_events: int = 0
    signal_events: int = 0
    tp_events: int = 0
    sl_events: int = 0

    # Position counts
    positions_opened: int = 0
    positions_closed_tp: int = 0
    positions_closed_sl: int = 0
    positions_closed_mixed: int = 0
    positions_abandoned: int = 0

    # Ignore counts
    signals_ignored_duplicate: int = 0
    signals_ignored_capital: int = 0
    signals_ignored_max_positions: int = 0
    signals_ignored_invalid: int = 0
    updates_no_position: int = 0

    # Liquidation
    positions_liquidated: int = 0

    # Capital
    initial_capital: float = 0.0
    final_capital: float = 0.0
    total_pnl: float = 0.0
    roi_pct: float = 0.0

    def __str__(self) -> str:
        lines = [
            "=" * 60,
            "BACKTEST RESULT",
            "=" * 60,
            f"Events:              {self.total_events:>8} (signals={self.signal_events}, tp={self.tp_events}, sl={self.sl_events})",
            f"Positions opened:    {self.positions_opened:>8}",
            f"  Closed TP only:    {self.positions_closed_tp:>8}",
            f"  Closed SL only:    {self.positions_closed_sl:>8}",
            f"  Closed TP+SL:      {self.positions_closed_mixed:>8}",
            f"  Abandoned:         {self.positions_abandoned:>8}",
            f"Ignored signals:",
            f"  Duplicate pair:    {self.signals_ignored_duplicate:>8}",
            f"  Capital:           {self.signals_ignored_capital:>8}",
            f"  Max positions:     {self.signals_ignored_max_positions:>8}",
            f"  Invalid prices:    {self.signals_ignored_invalid:>8}",
            f"Orphaned updates:    {self.updates_no_position:>8}",
            "-" * 60,
            f"Initial capital:     {self.initial_capital:>12.2f} USDT",
            f"Final capital:       {self.final_capital:>12.2f} USDT",
            f"Total PnL:           {self.total_pnl:>+12.2f} USDT",
            f"ROI:                 {self.roi_pct:>+11.2f}%",
            f"Elapsed:             {self.elapsed_seconds:>11.1f}s",
            "=" * 60,
        ]
        return "\n".join(lines)


def load_events(db_path: str | Path) -> list[Event]:
    """Load all signals and updates from parsed SQLite DB into a sorted event list."""
    conn = sqlite3.connect(str(db_path))
    events: list[Event] = []

    # Load signals
    rows = conn.execute(
        "SELECT message_id, pair, timestamp, entry, target_1, target_2, target_3, target_4, stop_loss_1 FROM signals"
    ).fetchall()
    for msg_id, pair, ts, entry, t1, t2, t3, t4, sl1 in rows:
        events.append(Event(
            timestamp=datetime.fromisoformat(ts),
            event_type="signal",
            message_id=msg_id,
            pair=pair,
            entry=entry,
            targets=[t1, t2, t3, t4],
            stop_loss=sl1,
        ))

    # Load TP updates
    rows = conn.execute(
        "SELECT message_id, reply_to_message_id, timestamp, pair, targets_hit FROM tp_updates"
    ).fetchall()
    for msg_id, reply_to, ts, pair, targets_json in rows:
        events.append(Event(
            timestamp=datetime.fromisoformat(ts),
            event_type="tp",
            message_id=msg_id,
            reply_to_message_id=reply_to,
            pair=pair,
            targets_hit=json.loads(targets_json),
        ))

    # Load SL updates
    rows = conn.execute(
        "SELECT message_id, reply_to_message_id, timestamp, pair, stop_loss_number FROM sl_updates"
    ).fetchall()
    for msg_id, reply_to, ts, pair, sl_num in rows:
        events.append(Event(
            timestamp=datetime.fromisoformat(ts),
            event_type="sl",
            message_id=msg_id,
            reply_to_message_id=reply_to,
            pair=pair,
            sl_number=sl_num,
        ))

    conn.close()

    # Sort chronologically, signals first at same timestamp
    type_order = {"signal": 0, "tp": 1, "sl": 1}
    events.sort(key=lambda e: (e.timestamp, type_order.get(e.event_type, 2), e.message_id))

    return events


def run_backtest(
    db_path: str | Path,
    config: BacktestConfig | None = None,
    allowed_pairs: set[str] | None = None,
) -> tuple[BacktestResult, Portfolio]:
    """Run a full backtest on parsed signal data.

    Args:
        db_path: Path to the parsed SQLite database.
        config: Backtest configuration. Uses defaults if None.
        allowed_pairs: If set, only process signals for these pairs (uppercase, e.g. {"BTCUSDT"}).

    Returns:
        Tuple of (BacktestResult summary, Portfolio with full state).
    """
    if config is None:
        config = BacktestConfig()

    start_time = time.time()
    result = BacktestResult(config=config, initial_capital=config.initial_capital)

    # Load and sort events
    events = load_events(db_path)

    # Filter to allowed pairs if specified
    if allowed_pairs is not None:
        allowed_upper = {p.upper() for p in allowed_pairs}
        # Track which signal message_ids are allowed (for TP/SL filtering)
        allowed_signal_ids: set[int] = set()
        filtered: list[Event] = []
        for e in events:
            if e.event_type == "signal":
                if e.pair and e.pair.upper() in allowed_upper:
                    allowed_signal_ids.add(e.message_id)
                    filtered.append(e)
            else:
                # Keep TP/SL only if their parent signal is allowed
                if e.reply_to_message_id in allowed_signal_ids:
                    filtered.append(e)
        events = filtered

    result.total_events = len(events)

    portfolio = Portfolio(config=config)

    timeout = timedelta(days=config.abandoned_timeout_days)

    # Process events chronologically
    for event in events:
        # Check for abandoned positions BEFORE processing the event
        _expire_abandoned(portfolio, event.timestamp, timeout, result)

        if event.event_type == "signal":
            result.signal_events += 1
            _handle_signal(event, portfolio)
        elif event.event_type == "tp":
            result.tp_events += 1
            _handle_tp(event, portfolio, result)
        elif event.event_type == "sl":
            result.sl_events += 1
            _handle_sl(event, portfolio, result)

    # Close remaining positions at end of data
    if events:
        last_ts = events[-1].timestamp
        _expire_abandoned(portfolio, last_ts, timeout, result)
        # Close anything still open (recently opened, within timeout)
        for pos in list(portfolio.positions.values()):
            pos.apply_abandoned(last_ts)
            portfolio.close_position(pos, last_ts, "abandoned")
            result.positions_abandoned += 1

    # Populate result
    result.positions_opened = portfolio.signals_opened
    result.signals_ignored_duplicate = portfolio.signals_ignored_duplicate
    result.signals_ignored_capital = portfolio.signals_ignored_capital
    result.signals_ignored_max_positions = portfolio.signals_ignored_max_positions
    result.signals_ignored_invalid = portfolio.signals_ignored_invalid
    result.final_capital = portfolio.total_capital
    result.total_pnl = portfolio.cumulative_pnl
    result.roi_pct = (result.total_pnl / config.initial_capital) * 100

    # Classify closed positions (exclude abandoned from TP/SL counts)
    for pos in portfolio.closed_positions:
        if pos.exit_reason == "ABANDONED":
            continue  # Already counted in positions_abandoned
        if pos.sl_hit and pos.tps_hit:
            result.positions_closed_mixed += 1
        elif pos.sl_hit:
            result.positions_closed_sl += 1
        elif pos.tps_hit:
            result.positions_closed_tp += 1

    result.elapsed_seconds = time.time() - start_time
    return result, portfolio


def _expire_abandoned(
    portfolio: Portfolio,
    current_time: datetime,
    timeout: timedelta,
    result: BacktestResult,
) -> None:
    """Close positions that have exceeded the abandoned timeout."""
    for pos in list(portfolio.positions.values()):
        if (current_time - pos.open_timestamp) > timeout:
            pos.apply_abandoned(current_time)
            portfolio.close_position(pos, current_time, "abandoned")
            result.positions_abandoned += 1


def _handle_signal(event: Event, portfolio: Portfolio) -> None:
    """Process a new signal event."""
    portfolio.open_position(
        signal_message_id=event.message_id,
        pair=event.pair,
        entry_price=event.entry,
        targets=event.targets,
        stop_loss=event.stop_loss,
        timestamp=event.timestamp,
    )


def _handle_tp(event: Event, portfolio: Portfolio, result: BacktestResult) -> None:
    """Process a TP update event."""
    pos = portfolio.get_position_by_signal(event.reply_to_message_id)
    if pos is None:
        result.updates_no_position += 1
        return

    for tp_level in sorted(event.targets_hit):
        pos.apply_tp(tp_level, event.timestamp)

    if pos.is_closed:
        portfolio.close_position(pos, event.timestamp, "tp")


def _handle_sl(event: Event, portfolio: Portfolio, result: BacktestResult) -> None:
    """Process an SL update event. Check liquidation first if leveraged."""
    pos = portfolio.get_position_by_signal(event.reply_to_message_id)
    if pos is None:
        result.updates_no_position += 1
        return

    # Liquidation check: if SL price is at or below liquidation price,
    # the position was liquidated before SL was reached.
    if pos.leverage > 1 and pos.stop_loss <= pos.liquidation_price:
        pos.apply_liquidation(event.timestamp)
        if pos.is_closed:
            portfolio.close_position(pos, event.timestamp, "liquidated")
            result.positions_liquidated += 1
        return

    pos.apply_sl(event.timestamp)
    if pos.is_closed:
        portfolio.close_position(pos, event.timestamp, "sl")
