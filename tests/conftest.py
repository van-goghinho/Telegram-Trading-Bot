"""Shared fixtures for parser tests."""

import pytest


@pytest.fixture
def v1_text():
    return """ORDIUSDT

Entry: 55.06

Target 1: 56.40
Target 2: 57.74
Target 3: 61.76
Target 4: 68.45

Stop loss: 52.39"""


@pytest.fixture
def v2_text():
    return """NFPUSDT
Volume(24H) Ranked: 15th

Entry: 0.729

Target 1: 0.748
Target 2: 0.767
Target 3: 0.824
Target 4: 0.919

Stop loss 1: 0.675
Stop loss 2: 0.539"""


@pytest.fixture
def v3_text():
    return """ILVUSDT 🆕

Volume(24H) Ranked: 233th/286

Risk Level: ⚠️ High
 - The volume rank outside the top 150.

Entry: 98.58

Target 1: 101.13
Target 2: 103.68
Target 3: 111.33
Target 4: 123.88

Stop loss 1: 96.00
Stop loss 2: 88.29"""


@pytest.fixture
def v4_text():
    return """🆕 BANANAS31USDT

Volume(24H) Ranked: 45th/629
Market Cap: 35.98M

Risk Level: ⚠️ High
 - The same symbol has already reached TP4 within the last 24 hours.
 - Market cap is below 50M.

➡️ Entry: 0.00423

🎯 Target 1: 0.00436
🎯 Target 2: 0.00449
🎯 Target 3: 0.00487
🎯 Target 4: 0.00551

🛑 Stop loss 1: 0.00396
🛑 Stop loss 2: 0.00321

📊 https://www.tradingview.com/chart?symbol=BINANCE%3ABANANAS31USDT.P"""


@pytest.fixture
def tp_update_compact():
    return "TAUSDT\n🎯 Target 1: 0.0387 ✅"


@pytest.fixture
def tp_update_multi():
    return "BTCUSDT\n🎯 Target 1: 41000 ✅\n🎯 Target 2: 42000 ✅\n🎯 Target 3: 44000 ✅"


@pytest.fixture
def sl_update_text():
    return "ZKJUSDT\n🛑 Stop loss 1: 0.0245 🛑"


@pytest.fixture
def daily_result_text():
    return "📅 03/26/2024 Daily Results (Beta Test)\n\nTotal Signals: 47\nHitted Take-Profits: 38"


@pytest.fixture
def momentum_text():
    return "⚡⚡⚡ BTC price decreased -2.00% within the last 15 minutes."
