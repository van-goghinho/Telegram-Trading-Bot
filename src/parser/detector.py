"""Message type and signal version detection."""

from datetime import datetime
from typing import Literal, Optional


MessageType = Literal["signal", "tp_update", "sl_update", "ignore"]
SignalVersion = Literal["v1", "v2", "v3", "v4"]


def get_text_from_entities(msg: dict) -> str:
    """Reconstruct full text from text_entities (preferred over 'text' field)."""
    entities = msg.get("text_entities", [])
    if not entities:
        return ""
    return "".join(e.get("text", "") for e in entities)


def detect_message_type(msg: dict) -> MessageType:
    """Detect whether a message is a signal, TP update, SL update, or should be ignored."""
    if msg.get("type") == "service":
        return "ignore"

    text = get_text_from_entities(msg)
    if not text or not text.strip():
        return "ignore"

    # Ignore patterns
    stripped = text.lstrip()
    if stripped.startswith("📅"):
        return "ignore"
    if stripped.startswith("⚡"):
        return "ignore"

    has_reply = msg.get("reply_to_message_id") is not None

    # TP update: has reply + contains ✅ with Target
    if has_reply and "✅" in text and "Target" in text:
        return "tp_update"

    # SL update: has reply + contains 🛑 with Stop loss
    if has_reply and "🛑" in text and "Stop loss" in text:
        return "sl_update"

    # Signal: contains Entry + Target 1 + Stop loss
    if "Entry:" in text and "Target 1:" in text and "Stop loss" in text:
        # Could be an old-format TP update (full copy with ✅) without reply_to
        # We treat these as signals for now; the pipeline will handle ✅ detection
        return "signal"

    return "ignore"


def detect_signal_version(text: str, timestamp: datetime) -> Optional[SignalVersion]:
    """Detect signal format version from text content and date."""
    if "Market Cap:" in text:
        return "v4"
    if "Risk Level:" in text:
        return "v3"
    if "Volume(24H) Rank" in text:
        return "v2"
    # V1: early messages or simple format without volume rank
    if "Entry:" in text and "Target 1:" in text:
        return "v1"
    return None
