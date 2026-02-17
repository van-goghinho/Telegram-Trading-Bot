"""Cross-validation of backtest results against Daily Results from the channel."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class DailyResult:
    """Parsed Daily Result from the channel."""

    date: str  # "2024-03-26"
    message_id: int
    tp1_pairs: list[str] = field(default_factory=list)
    tp2_pairs: list[str] = field(default_factory=list)
    tp3_pairs: list[str] = field(default_factory=list)
    tp4_pairs: list[str] = field(default_factory=list)
    sl_pairs: list[str] = field(default_factory=list)
    running_pairs: list[str] = field(default_factory=list)

    @property
    def total_tp_hits(self) -> int:
        return len(self.tp1_pairs) + len(self.tp2_pairs) + len(self.tp3_pairs) + len(self.tp4_pairs)

    @property
    def total_signals(self) -> int:
        return self.total_tp_hits + len(self.sl_pairs) + len(self.running_pairs)


DATE_PATTERN = re.compile(r"📅\s*(\d{2}/\d{2}/\d{4})")
TP_SECTION = re.compile(r"✅\s*Hitted target (\d):\s*(.+?)(?:\n———|$)", re.DOTALL)
SL_SECTION = re.compile(r"(?:🛑|❌)\s*(?:Hitted )?[Ss]top [Ll]oss(?:es)?:\s*(.+?)(?:\n———|$)", re.DOTALL)
RUNNING_SECTION = re.compile(r"➡️\s*Running:\s*(.+?)(?:\n———|$)", re.DOTALL)


def _split_pairs(text: str) -> list[str]:
    """Split comma/space-separated pair names, normalize to USDT format."""
    pairs = re.split(r"[,\s]+", text.strip())
    result = []
    for p in pairs:
        p = p.strip().upper()
        if p and p not in ("", "-", "—"):
            if not p.endswith("USDT"):
                p = p + "USDT"
            result.append(p)
    return result


def parse_daily_results(json_path: str | Path) -> list[DailyResult]:
    """Parse all Daily Results messages from the Telegram export JSON."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    results = []
    for msg in data["messages"]:
        text = "".join(e.get("text", "") for e in msg.get("text_entities", []))
        if not text.startswith("📅"):
            continue

        date_match = DATE_PATTERN.search(text)
        if not date_match:
            continue

        # Parse date MM/DD/YYYY → YYYY-MM-DD
        raw_date = date_match.group(1)
        try:
            dt = datetime.strptime(raw_date, "%m/%d/%Y")
            date_str = dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

        dr = DailyResult(date=date_str, message_id=msg["id"])

        # TP sections
        for match in TP_SECTION.finditer(text):
            tp_level = int(match.group(1))
            pairs = _split_pairs(match.group(2))
            if tp_level == 1:
                dr.tp1_pairs = pairs
            elif tp_level == 2:
                dr.tp2_pairs = pairs
            elif tp_level == 3:
                dr.tp3_pairs = pairs
            elif tp_level == 4:
                dr.tp4_pairs = pairs

        # SL section
        sl_match = SL_SECTION.search(text)
        if sl_match:
            dr.sl_pairs = _split_pairs(sl_match.group(1))

        # Running section
        run_match = RUNNING_SECTION.search(text)
        if run_match:
            dr.running_pairs = _split_pairs(run_match.group(1))

        results.append(dr)

    return results


@dataclass
class ValidationReport:
    """Comparison between backtest and Daily Results."""

    total_daily_results: int = 0
    total_channel_tp_hits: int = 0
    total_channel_sl_hits: int = 0
    sample_comparisons: list[dict] = field(default_factory=list)

    def __str__(self) -> str:
        lines = [
            "=" * 65,
            "DAILY RESULTS VALIDATION",
            "=" * 65,
            f"Daily Results parsed:    {self.total_daily_results}",
            f"Channel TP hits (total): {self.total_channel_tp_hits}",
            f"Channel SL hits (total): {self.total_channel_sl_hits}",
        ]
        if self.total_channel_tp_hits + self.total_channel_sl_hits > 0:
            wr = self.total_channel_tp_hits / (self.total_channel_tp_hits + self.total_channel_sl_hits) * 100
            lines.append(f"Channel win rate:        {wr:.1f}%")
        lines.append("")
        lines.append("Sample daily comparisons:")
        for c in self.sample_comparisons[:10]:
            lines.append(f"  {c['date']}: TP={c['channel_tp']} SL={c['channel_sl']} Running={c['channel_running']}")
        lines.append("=" * 65)
        return "\n".join(lines)


def validate_against_daily(json_path: str | Path) -> ValidationReport:
    """Run validation by parsing Daily Results and computing channel stats."""
    daily_results = parse_daily_results(json_path)

    report = ValidationReport()
    report.total_daily_results = len(daily_results)

    for dr in daily_results:
        report.total_channel_tp_hits += dr.total_tp_hits
        report.total_channel_sl_hits += len(dr.sl_pairs)
        report.sample_comparisons.append({
            "date": dr.date,
            "channel_tp": dr.total_tp_hits,
            "channel_sl": len(dr.sl_pairs),
            "channel_running": len(dr.running_pairs),
        })

    return report
