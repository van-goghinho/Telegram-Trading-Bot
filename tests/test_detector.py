"""Tests for message type and version detection."""

from datetime import datetime, timezone

from src.parser.detector import detect_message_type, detect_signal_version


class TestDetectMessageType:
    def _make_msg(self, text, msg_type="message", reply_to=None):
        msg = {
            "id": 1,
            "type": msg_type,
            "text_entities": [{"type": "plain", "text": text}],
        }
        if reply_to is not None:
            msg["reply_to_message_id"] = reply_to
        return msg

    def test_signal_detected(self, v1_text):
        assert detect_message_type(self._make_msg(v1_text)) == "signal"

    def test_signal_v4_detected(self, v4_text):
        assert detect_message_type(self._make_msg(v4_text)) == "signal"

    def test_tp_update_detected(self, tp_update_compact):
        msg = self._make_msg(tp_update_compact, reply_to=100)
        assert detect_message_type(msg) == "tp_update"

    def test_sl_update_detected(self, sl_update_text):
        msg = self._make_msg(sl_update_text, reply_to=100)
        assert detect_message_type(msg) == "sl_update"

    def test_service_ignored(self):
        msg = self._make_msg("anything", msg_type="service")
        assert detect_message_type(msg) == "ignore"

    def test_daily_result_ignored(self, daily_result_text):
        assert detect_message_type(self._make_msg(daily_result_text)) == "ignore"

    def test_momentum_ignored(self, momentum_text):
        assert detect_message_type(self._make_msg(momentum_text)) == "ignore"

    def test_empty_text_ignored(self):
        msg = {"id": 1, "type": "message", "text_entities": []}
        assert detect_message_type(msg) == "ignore"


class TestDetectSignalVersion:
    def test_v1(self, v1_text):
        ts = datetime(2023, 12, 24, tzinfo=timezone.utc)
        assert detect_signal_version(v1_text, ts) == "v1"

    def test_v2(self, v2_text):
        ts = datetime(2024, 2, 1, tzinfo=timezone.utc)
        assert detect_signal_version(v2_text, ts) == "v2"

    def test_v3(self, v3_text):
        ts = datetime(2024, 6, 1, tzinfo=timezone.utc)
        assert detect_signal_version(v3_text, ts) == "v3"

    def test_v4(self, v4_text):
        ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
        assert detect_signal_version(v4_text, ts) == "v4"
