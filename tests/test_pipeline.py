"""Tests for the parsing pipeline."""

import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from src.parser.pipeline import run_pipeline

DATA_PATH = Path("/home/debian/Telegram-Trading-Bot/data/raw/result.json")


def _make_test_json(messages: list[dict]) -> str:
    """Create a temporary JSON file with test messages."""
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump({"messages": messages}, tmp, ensure_ascii=False)
    tmp.close()
    return tmp.name


def _make_msg(msg_id, text, date_unixtime="1706745600", reply_to=None, msg_type="message"):
    msg = {
        "id": msg_id,
        "type": msg_type,
        "date": "2024-02-01T00:00:00",
        "date_unixtime": date_unixtime,
        "text": text,
        "text_entities": [{"type": "plain", "text": text}],
    }
    if reply_to is not None:
        msg["reply_to_message_id"] = reply_to
    return msg


class TestPipelineUnit:
    def test_empty_json(self):
        json_path = _make_test_json([])
        db_path = tempfile.mktemp(suffix=".db")
        report = run_pipeline(json_path, db_path)
        assert report.total_messages == 0
        assert report.signals_parsed == 0

    def test_signal_and_updates(self):
        signal_text = """BTCUSDT

Entry: 50000

Target 1: 51000
Target 2: 52000
Target 3: 54000
Target 4: 58000

Stop loss: 48000"""

        tp_text = "BTCUSDT\n🎯 Target 1: 51000 ✅"
        sl_text = "BTCUSDT\n🛑 Stop loss 1: 48000 🛑"

        messages = [
            _make_msg(1, signal_text, "1706745600"),
            _make_msg(2, tp_text, "1706746000", reply_to=1),
            _make_msg(3, sl_text, "1706746500", reply_to=1),
        ]

        json_path = _make_test_json(messages)
        db_path = tempfile.mktemp(suffix=".db")
        report = run_pipeline(json_path, db_path)

        assert report.signals_parsed == 1
        assert report.tp_updates_parsed == 1
        assert report.sl_updates_parsed == 1
        assert report.tp_updates_linked == 1
        assert report.tp_updates_orphaned == 0
        assert report.errors == 0

    def test_ignored_messages(self):
        messages = [
            _make_msg(1, "📅 Daily Results", "1706745600"),
            _make_msg(2, "⚡⚡⚡ BTC dropped", "1706745601"),
            _make_msg(3, "Random text", "1706745602"),
            _make_msg(4, "", "1706745603", msg_type="service"),
        ]
        json_path = _make_test_json(messages)
        db_path = tempfile.mktemp(suffix=".db")
        report = run_pipeline(json_path, db_path)

        assert report.ignored_messages == 4
        assert report.signals_parsed == 0

    def test_v4_signal(self):
        v4_text = """🆕 BANANAS31USDT

Volume(24H) Ranked: 45th/629
Market Cap: 35.98M

Risk Level: ⚠️ High
 - Market cap is below 50M.

➡️ Entry: 0.00423

🎯 Target 1: 0.00436
🎯 Target 2: 0.00449
🎯 Target 3: 0.00487
🎯 Target 4: 0.00551

🛑 Stop loss 1: 0.00396
🛑 Stop loss 2: 0.00321

📊 https://www.tradingview.com/chart?symbol=BINANCE%3ABANANAS31USDT.P"""

        messages = [_make_msg(1, v4_text, "1735689600")]
        json_path = _make_test_json(messages)
        db_path = tempfile.mktemp(suffix=".db")
        report = run_pipeline(json_path, db_path)

        assert report.signals_parsed == 1
        assert report.signals_by_version.get("v4") == 1

        # Verify DB content
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT pair, entry, market_cap, is_new FROM signals").fetchone()
        assert row[0] == "BANANAS31USDT"
        assert abs(row[1] - 0.00423) < 1e-8
        assert row[2] == "35.98M"
        assert row[3] == 1
        conn.close()


@pytest.mark.integration
class TestPipelineIntegration:
    @pytest.mark.skipif(not DATA_PATH.exists(), reason="result.json not available")
    def test_full_pipeline(self):
        db_path = tempfile.mktemp(suffix=".db")
        report = run_pipeline(str(DATA_PATH), db_path)

        print(report)

        # Signals
        assert report.signals_parsed > 20000, f"Only {report.signals_parsed} signals parsed"

        # TP updates
        assert report.tp_updates_parsed > 10000, f"Only {report.tp_updates_parsed} TP updates"

        # SL updates
        assert report.sl_updates_parsed > 3000, f"Only {report.sl_updates_parsed} SL updates"

        # Linking rate
        if report.tp_updates_parsed > 0:
            link_rate = report.tp_updates_linked / report.tp_updates_parsed
            assert link_rate > 0.90, f"TP linking rate too low: {link_rate:.1%}"

        # Error rate
        total_attempted = report.total_messages - report.ignored_messages
        if total_attempted > 0:
            error_rate = report.errors / total_attempted
            assert error_rate < 0.10, f"Error rate too high: {error_rate:.1%}"

        # Performance
        assert report.elapsed_seconds < 60, f"Too slow: {report.elapsed_seconds:.1f}s"
