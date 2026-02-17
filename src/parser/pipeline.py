"""Main parsing pipeline: JSON → detect → extract → validate → SQLite."""

import json
import logging
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.models.signals import SLUpdate, TPUpdate, TradingSignal
from src.parser.detector import detect_message_type, detect_signal_version, get_text_from_entities
from src.parser.extractor import extract_signal, extract_sl_update, extract_tp_update
from src.storage.repository import (
    insert_parse_error,
    insert_signal,
    insert_sl_update,
    insert_tp_update,
)
from src.storage.schema import create_database

logger = logging.getLogger(__name__)


@dataclass
class ParseReport:
    """Summary of parsing results."""

    total_messages: int = 0
    ignored_messages: int = 0
    signals_parsed: int = 0
    tp_updates_parsed: int = 0
    sl_updates_parsed: int = 0
    errors: int = 0
    signals_by_version: dict[str, int] = field(default_factory=dict)
    elapsed_seconds: float = 0.0

    # Linking stats (filled after all parsing)
    tp_updates_linked: int = 0
    tp_updates_orphaned: int = 0
    sl_updates_linked: int = 0
    sl_updates_orphaned: int = 0

    def __str__(self) -> str:
        total_parsed = self.signals_parsed + self.tp_updates_parsed + self.sl_updates_parsed
        lines = [
            "=" * 60,
            "PARSE REPORT",
            "=" * 60,
            f"Total messages:      {self.total_messages:>8}",
            f"Ignored:             {self.ignored_messages:>8}",
            f"Signals parsed:      {self.signals_parsed:>8}",
            f"  By version:        {self.signals_by_version}",
            f"TP updates parsed:   {self.tp_updates_parsed:>8}",
            f"  Linked to signal:  {self.tp_updates_linked:>8}",
            f"  Orphaned:          {self.tp_updates_orphaned:>8}",
            f"SL updates parsed:   {self.sl_updates_parsed:>8}",
            f"  Linked to signal:  {self.sl_updates_linked:>8}",
            f"  Orphaned:          {self.sl_updates_orphaned:>8}",
            f"Errors:              {self.errors:>8}",
            f"Parse rate:          {self.signals_parsed / max(self.total_messages - self.ignored_messages, 1) * 100:>7.1f}%",
            f"Elapsed:             {self.elapsed_seconds:>7.1f}s",
            "=" * 60,
        ]
        return "\n".join(lines)


def _parse_timestamp(msg: dict) -> datetime:
    """Parse message timestamp from date_unixtime or date field."""
    unixtime = msg.get("date_unixtime")
    if unixtime:
        return datetime.fromtimestamp(int(unixtime), tz=timezone.utc)
    date_str = msg.get("date", "")
    if date_str:
        return datetime.fromisoformat(date_str.replace("T", " "))
    raise ValueError(f"No timestamp found in message {msg.get('id')}")


def run_pipeline(
    json_path: str | Path,
    db_path: str | Path,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> ParseReport:
    """Run the full parsing pipeline.

    Args:
        json_path: Path to Telegram export JSON.
        db_path: Path to output SQLite database.
        date_from: Optional start date filter (inclusive).
        date_to: Optional end date filter (exclusive).

    Returns:
        ParseReport with summary statistics.
    """
    report = ParseReport()
    start_time = time.time()

    # Load JSON
    logger.info("Loading JSON from %s...", json_path)
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    messages = data.get("messages", [])
    report.total_messages = len(messages)
    logger.info("Loaded %d messages", report.total_messages)

    # Create database
    conn = create_database(db_path)
    signal_ids: set[int] = set()

    try:
        for msg in messages:
            msg_id = msg.get("id")

            # Parse timestamp
            try:
                timestamp = _parse_timestamp(msg)
            except (ValueError, TypeError):
                continue

            # Date filter
            if date_from and timestamp < date_from:
                report.ignored_messages += 1
                continue
            if date_to and timestamp >= date_to:
                report.ignored_messages += 1
                continue

            # Detect message type
            msg_type = detect_message_type(msg)
            if msg_type == "ignore":
                report.ignored_messages += 1
                continue

            text = get_text_from_entities(msg)

            if msg_type == "signal":
                _process_signal(conn, msg, msg_id, text, timestamp, report, signal_ids)
            elif msg_type == "tp_update":
                _process_tp_update(conn, msg, msg_id, text, timestamp, report)
            elif msg_type == "sl_update":
                _process_sl_update(conn, msg, msg_id, text, timestamp, report)

        conn.commit()

        # Compute linking stats
        _compute_linking_stats(conn, report, signal_ids)

    finally:
        conn.close()

    report.elapsed_seconds = time.time() - start_time
    return report


def _process_signal(
    conn: sqlite3.Connection,
    msg: dict,
    msg_id: int,
    text: str,
    timestamp: datetime,
    report: ParseReport,
    signal_ids: set[int],
) -> None:
    """Process a signal message."""
    version = detect_signal_version(text, timestamp)
    if not version:
        report.errors += 1
        insert_parse_error(conn, msg_id, "version_detection", "Could not detect version", text[:200])
        return

    data = extract_signal(text, version)
    if not data:
        report.errors += 1
        insert_parse_error(conn, msg_id, "extraction", f"Failed to extract {version} signal", text[:200])
        return

    try:
        signal = TradingSignal(
            message_id=msg_id,
            timestamp=timestamp,
            version=version,
            **data,
        )
        insert_signal(conn, signal)
        signal_ids.add(msg_id)
        report.signals_parsed += 1
        report.signals_by_version[version] = report.signals_by_version.get(version, 0) + 1
    except Exception as e:
        report.errors += 1
        insert_parse_error(conn, msg_id, "validation", str(e), text[:200])


def _process_tp_update(
    conn: sqlite3.Connection,
    msg: dict,
    msg_id: int,
    text: str,
    timestamp: datetime,
    report: ParseReport,
) -> None:
    """Process a TP update message."""
    data = extract_tp_update(text)
    if not data:
        report.errors += 1
        insert_parse_error(conn, msg_id, "tp_extraction", "Failed to extract TP update", text[:200])
        return

    try:
        update = TPUpdate(
            message_id=msg_id,
            reply_to_message_id=msg["reply_to_message_id"],
            timestamp=timestamp,
            pair=data["pair"],
            targets_hit=data["targets_hit"],
            target_prices={int(k): v for k, v in data["target_prices"].items()},
        )
        insert_tp_update(conn, update)
        report.tp_updates_parsed += 1
    except Exception as e:
        report.errors += 1
        insert_parse_error(conn, msg_id, "tp_validation", str(e), text[:200])


def _process_sl_update(
    conn: sqlite3.Connection,
    msg: dict,
    msg_id: int,
    text: str,
    timestamp: datetime,
    report: ParseReport,
) -> None:
    """Process an SL update message."""
    data = extract_sl_update(text)
    if not data:
        report.errors += 1
        insert_parse_error(conn, msg_id, "sl_extraction", "Failed to extract SL update", text[:200])
        return

    try:
        update = SLUpdate(
            message_id=msg_id,
            reply_to_message_id=msg["reply_to_message_id"],
            timestamp=timestamp,
            **data,
        )
        insert_sl_update(conn, update)
        report.sl_updates_parsed += 1
    except Exception as e:
        report.errors += 1
        insert_parse_error(conn, msg_id, "sl_validation", str(e), text[:200])


def _compute_linking_stats(
    conn: sqlite3.Connection,
    report: ParseReport,
    signal_ids: set[int],
) -> None:
    """Compute how many updates are linked to known signals."""
    cursor = conn.execute("SELECT reply_to_message_id FROM tp_updates")
    for (reply_id,) in cursor:
        if reply_id in signal_ids:
            report.tp_updates_linked += 1
        else:
            report.tp_updates_orphaned += 1

    cursor = conn.execute("SELECT reply_to_message_id FROM sl_updates")
    for (reply_id,) in cursor:
        if reply_id in signal_ids:
            report.sl_updates_linked += 1
        else:
            report.sl_updates_orphaned += 1
