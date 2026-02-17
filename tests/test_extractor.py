"""Tests for regex-based extraction."""

from decimal import Decimal

from src.parser.extractor import extract_signal, extract_sl_update, extract_tp_update


class TestExtractSignal:
    def test_v1_basic(self, v1_text):
        data = extract_signal(v1_text, "v1")
        assert data is not None
        assert data["pair"] == "ORDIUSDT"
        assert data["entry"] == "55.06"
        assert data["target_1"] == "56.40"
        assert data["target_4"] == "68.45"
        assert data["stop_loss_1"] == "52.39"
        assert "stop_loss_2" not in data

    def test_v2_with_volume(self, v2_text):
        data = extract_signal(v2_text, "v2")
        assert data is not None
        assert data["pair"] == "NFPUSDT"
        assert data["volume_rank"] == 15
        assert data["stop_loss_1"] == "0.675"
        assert data["stop_loss_2"] == "0.539"

    def test_v3_with_risk(self, v3_text):
        data = extract_signal(v3_text, "v3")
        assert data is not None
        assert data["pair"] == "ILVUSDT"
        assert data["is_new"] is True
        assert data["volume_rank"] == 233
        assert data["volume_total_pairs"] == 286
        assert data["risk_level"]["level"] == "High"
        assert len(data["risk_level"]["reasons"]) >= 1

    def test_v4_full(self, v4_text):
        data = extract_signal(v4_text, "v4")
        assert data is not None
        assert data["pair"] == "BANANAS31USDT"
        assert data["entry"] == "0.00423"
        assert data["is_new"] is True
        assert data["market_cap"] == "35.98M"
        assert data["volume_rank"] == 45
        assert data["volume_total_pairs"] == 629
        assert data["risk_level"]["level"] == "High"
        assert len(data["risk_level"]["reasons"]) == 2
        assert data["tradingview_url"] is not None
        assert "BANANAS31USDT" in data["tradingview_url"]

    def test_returns_none_for_garbage(self):
        assert extract_signal("hello world", "v1") is None

    def test_returns_none_missing_targets(self):
        text = "BTCUSDT\nEntry: 50000\nTarget 1: 51000\nStop loss: 49000"
        assert extract_signal(text, "v1") is None


class TestExtractTPUpdate:
    def test_compact_single(self, tp_update_compact):
        data = extract_tp_update(tp_update_compact)
        assert data is not None
        assert data["pair"] == "TAUSDT"
        assert data["targets_hit"] == [1]
        assert data["target_prices"][1] == "0.0387"

    def test_multi_targets(self, tp_update_multi):
        data = extract_tp_update(tp_update_multi)
        assert data is not None
        assert data["pair"] == "BTCUSDT"
        assert data["targets_hit"] == [1, 2, 3]
        assert len(data["target_prices"]) == 3

    def test_returns_none_no_checkmark(self):
        assert extract_tp_update("BTCUSDT\nTarget 1: 50000") is None


class TestExtractSLUpdate:
    def test_sl_basic(self, sl_update_text):
        data = extract_sl_update(sl_update_text)
        assert data is not None
        assert data["pair"] == "ZKJUSDT"
        assert data["stop_loss_number"] == 1
        assert data["stop_loss_price"] == "0.0245"

    def test_returns_none_no_skull(self):
        assert extract_sl_update("BTCUSDT\nStop loss 1: 49000") is None
