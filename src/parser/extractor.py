"""Regex-based extraction of trading signals and updates."""

import re
from decimal import Decimal, InvalidOperation
from typing import Optional


# --- Common patterns ---

PAIR_PATTERN = re.compile(r"^[🆕\s]*([^\s]+USDT)", re.MULTILINE)
ENTRY_PATTERN = re.compile(r"(?:➡️\s*)?Entry:\s*([\d.]+)")
TARGET_PATTERN = re.compile(r"(?:🎯\s*)?Target\s+(\d):\s*([\d.]+)")
STOP_LOSS_PATTERN = re.compile(r"(?:🛑\s*)?Stop loss\s*(\d)?:\s*(-?[\d.]+)")

# V2+ metadata
VOLUME_RANK_SIMPLE = re.compile(
    r"Volume\(24H\)\s+Rank(?:ed)?:\s*(?:🏅\s*)?(\d+)(?:st|nd|rd|th)"
)
VOLUME_RANK_WITH_TOTAL = re.compile(
    r"Volume\(24H\)\s+Rank(?:ed)?:\s*(?:🏅\s*)?(\d+)(?:st|nd|rd|th)/(\d+)"
)

# V3+ metadata
RISK_LEVEL_PATTERN = re.compile(r"Risk Level:\s*([🟢⚠️🔴🟡]+)\s*(Normal|High|Medium)")
RISK_REASON_PATTERN = re.compile(r"^\s*-\s*(.+?)(?:\s*\(.*?\))?\s*$", re.MULTILINE)

# V4 metadata
MARKET_CAP_PATTERN = re.compile(r"Market Cap:\s*([\d.]+[MBK]?)")
TRADINGVIEW_PATTERN = re.compile(r"https://www\.tradingview\.com/chart\?symbol=\S+")

# Update patterns
TP_HIT_PATTERN = re.compile(r"(?:🎯\s*)?Target\s+(\d):\s*([\d.]+)\s*✅")
SL_HIT_PATTERN = re.compile(r"(?:🛑\s*)?Stop loss\s+(\d):\s*(-?[\d.]+)\s*🛑")


def extract_signal(text: str, version: str) -> Optional[dict]:
    """Extract signal data from text based on detected version."""
    pair_match = PAIR_PATTERN.search(text)
    if not pair_match:
        return None

    entry_match = ENTRY_PATTERN.search(text)
    if not entry_match:
        return None

    targets = TARGET_PATTERN.findall(text)
    if len(targets) < 4:
        return None

    sl_matches = STOP_LOSS_PATTERN.findall(text)
    if not sl_matches:
        return None

    # Validate all prices are parseable
    try:
        entry_val = Decimal(entry_match.group(1))
        target_vals = {int(n): Decimal(p) for n, p in targets[:4]}
        sl1_val = Decimal(sl_matches[0][1])
    except (InvalidOperation, ValueError):
        return None

    data = {
        "pair": pair_match.group(1),
        "entry": entry_match.group(1),
        "target_1": targets[0][1],
        "target_2": targets[1][1],
        "target_3": targets[2][1],
        "target_4": targets[3][1],
        "stop_loss_1": sl_matches[0][1],
        "is_new": "🆕" in text,
    }

    # SL2
    if len(sl_matches) >= 2:
        data["stop_loss_2"] = sl_matches[1][1]

    # V2+ metadata
    if version in ("v2", "v3", "v4"):
        vol_match = VOLUME_RANK_WITH_TOTAL.search(text)
        if vol_match:
            data["volume_rank"] = int(vol_match.group(1))
            data["volume_total_pairs"] = int(vol_match.group(2))
        else:
            vol_match = VOLUME_RANK_SIMPLE.search(text)
            if vol_match:
                data["volume_rank"] = int(vol_match.group(1))

    # V3+ metadata
    if version in ("v3", "v4"):
        risk_match = RISK_LEVEL_PATTERN.search(text)
        if risk_match:
            emoji, level = risk_match.groups()
            # Extract reasons between Risk Level line and Entry line
            reasons = []
            risk_end = risk_match.end()
            entry_pos = text.find("Entry:", risk_end)
            if entry_pos > risk_end:
                risk_section = text[risk_end:entry_pos]
                reasons = [
                    r.strip()
                    for r in RISK_REASON_PATTERN.findall(risk_section)
                    if r.strip()
                ]
            data["risk_level"] = {
                "emoji": emoji,
                "level": level,
                "reasons": reasons,
            }

    # V4 metadata
    if version == "v4":
        mcap_match = MARKET_CAP_PATTERN.search(text)
        if mcap_match:
            data["market_cap"] = mcap_match.group(1)

        tv_match = TRADINGVIEW_PATTERN.search(text)
        if tv_match:
            data["tradingview_url"] = tv_match.group(0)

    return data


def extract_tp_update(text: str) -> Optional[dict]:
    """Extract TP update data. Returns pair + list of targets hit."""
    pair_match = PAIR_PATTERN.search(text)
    if not pair_match:
        return None

    hits = TP_HIT_PATTERN.findall(text)
    if not hits:
        return None

    return {
        "pair": pair_match.group(1),
        "targets_hit": [int(n) for n, _ in hits],
        "target_prices": {int(n): p for n, p in hits},
    }


def extract_sl_update(text: str) -> Optional[dict]:
    """Extract SL update data."""
    pair_match = PAIR_PATTERN.search(text)
    if not pair_match:
        return None

    sl_match = SL_HIT_PATTERN.search(text)
    if not sl_match:
        return None

    return {
        "pair": pair_match.group(1),
        "stop_loss_number": int(sl_match.group(1)),
        "stop_loss_price": sl_match.group(2),
    }
