"""Optimize backtest parameters for Hyperliquid-only pairs.

Tests reasonable variations of slots, allocation, and leverage
without overfitting. Uses the same methodology as Phase 3 calibration.
"""

import json
import ssl
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.analysis.metrics import calculate_metrics
from src.backtest.engine import run_backtest
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
CAPITAL = 1_000
FEE = 0.06


def fetch_hyperliquid_pairs() -> set[str]:
    url = "https://api.hyperliquid.xyz/info"
    payload = json.dumps({"type": "meta"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx) as resp:
        data = json.loads(resp.read())
    return {item["name"].upper() + "USDT" for item in data["universe"]}


def run_scenario(name: str, slots: int, alloc: float, leverage: int, hl_pairs: set[str]) -> dict:
    config = BacktestConfig(
        initial_capital=CAPITAL,
        allocation_pct=alloc,
        max_open_positions=slots,
        tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
        ignore_duplicates=True,
        abandoned_timeout_days=30,
        skip_invalid_prices=True,
        trading_fee_pct=FEE,
        leverage=leverage,
    )
    result, portfolio = run_backtest(str(DB_PATH), config, allowed_pairs=hl_pairs)
    metrics = calculate_metrics(portfolio, CAPITAL)
    return {
        "name": name,
        "slots": slots,
        "alloc": alloc,
        "leverage": leverage,
        "pos_size": CAPITAL * alloc / 100 * leverage,
        "positions": result.positions_opened,
        "ignored_slots": result.signals_ignored_max_positions,
        "liquidations": result.positions_liquidated,
        "win_rate": metrics.win_rate,
        "pnl": metrics.total_pnl,
        "roi": metrics.roi_pct,
        "cagr": metrics.cagr,
        "max_dd": metrics.max_drawdown_pct,
        "sharpe": metrics.sharpe_ratio,
        "sortino": metrics.sortino_ratio,
        "pf": metrics.profit_factor,
        "monthly_pos": sum(1 for r in metrics.monthly_returns.values() if r > 0),
        "monthly_tot": len(metrics.monthly_returns),
        "worst_month": min(metrics.monthly_returns.values()) if metrics.monthly_returns else 0,
    }


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found.")
        return

    print("Fetching Hyperliquid pairs...")
    hl_pairs = fetch_hyperliquid_pairs()
    print(f"  {len(hl_pairs)} pairs\n")

    results = []

    # ──────────────────────────────────────────────
    # PART 1: Slot/Allocation grid (leverage 2x)
    # Keep ~80% capital at risk: alloc = 80% / slots
    # Also test slight over/under allocation
    # ──────────────────────────────────────────────
    print("=" * 90)
    print("PART 1 — Slots & Allocation (Leverage 2x, Fee 0.06%)")
    print("=" * 90)

    slot_alloc_scenarios = [
        # Profil A: Sniper
        ("Sniper 5s/16%", 5, 16.0, 2),
        ("Sniper 5s/18%", 5, 18.0, 2),
        # Profil B: Standard (baseline)
        ("Standard 10s/8%", 10, 8.0, 2),
        ("Standard 10s/9%", 10, 9.0, 2),
        ("Standard 10s/10%", 10, 10.0, 2),
        # Between Sniper and Standard
        ("Hybrid 7s/11%", 7, 11.0, 2),
        ("Hybrid 8s/10%", 8, 10.0, 2),
        # Profil C: Fonds
        ("Fonds 15s/5%", 15, 5.0, 2),
        ("Fonds 20s/4%", 20, 4.0, 2),
    ]

    for name, slots, alloc, lev in slot_alloc_scenarios:
        print(f"  Running {name}...")
        r = run_scenario(name, slots, alloc, lev, hl_pairs)
        results.append(r)

    print_table("SLOTS & ALLOCATION — Levier 2x", results)

    # ──────────────────────────────────────────────
    # PART 2: Leverage sensitivity on best profiles
    # ──────────────────────────────────────────────
    print("\n\n" + "=" * 90)
    print("PART 2 — Leverage sensitivity (top 3 profils)")
    print("=" * 90)

    # Pick top 3 from Part 1 by ROI/DD ratio
    ranked = sorted(results, key=lambda r: r["roi"] / r["max_dd"] if r["max_dd"] > 0 else 0, reverse=True)
    top3 = ranked[:3]

    lev_results = []
    for base in top3:
        for lev in [1, 2, 3]:
            name = f"{base['name'].split()[0]} {base['slots']}s/{base['alloc']:.0f}% @{lev}x"
            print(f"  Running {name}...")
            r = run_scenario(name, base["slots"], base["alloc"], lev, hl_pairs)
            lev_results.append(r)

    print_table("LEVERAGE SENSITIVITY", lev_results)

    # ──────────────────────────────────────────────
    # PART 3: Final recommendation
    # ──────────────────────────────────────────────
    all_results = results + lev_results
    # Filter out liquidations > 0
    safe = [r for r in all_results if r["liquidations"] == 0]
    # Rank by ROI/DD
    safe_ranked = sorted(safe, key=lambda r: r["roi"] / r["max_dd"] if r["max_dd"] > 0 else 0, reverse=True)

    print(f"\n\n{'='*90}")
    print("RECOMMANDATION FINALE")
    print(f"{'='*90}")
    print("\nTop 5 par ROI/MaxDD (0 liquidation) :\n")

    header = f"  {'Scénario':28s} | {'ROI':>7} | {'CAGR':>6} | {'MaxDD':>6} | {'ROI/DD':>6} | {'Sharpe':>6} | {'Trades':>6} | {'WR':>5} | {'Liq':>3}"
    print(header)
    print(f"  {'-'*85}")

    for r in safe_ranked[:5]:
        ratio = r["roi"] / r["max_dd"] if r["max_dd"] > 0 else 0
        print(f"  {r['name']:28s} | {r['roi']:>+6.1f}% | {r['cagr']:>+5.1f}% | {r['max_dd']:>5.2f}% | {ratio:>5.1f}x | {r['sharpe']:>6.2f} | {r['positions']:>6} | {r['win_rate']:>4.1f}% | {r['liquidations']:>3}")

    print(f"\nTop 5 par ROI absolu (0 liquidation) :\n")
    roi_ranked = sorted(safe, key=lambda r: r["roi"], reverse=True)
    print(header)
    print(f"  {'-'*85}")
    for r in roi_ranked[:5]:
        ratio = r["roi"] / r["max_dd"] if r["max_dd"] > 0 else 0
        print(f"  {r['name']:28s} | {r['roi']:>+6.1f}% | {r['cagr']:>+5.1f}% | {r['max_dd']:>5.2f}% | {ratio:>5.1f}x | {r['sharpe']:>6.2f} | {r['positions']:>6} | {r['win_rate']:>4.1f}% | {r['liquidations']:>3}")

    print(f"\n{'='*90}")


def print_table(title: str, rows: list[dict]):
    print(f"\n{title}")
    print(f"{'-'*130}")
    header = (
        f"  {'Scénario':28s} | {'Slots':>5} | {'Alloc':>5} | {'Lev':>3} | {'$/Pos':>6} | "
        f"{'Trades':>6} | {'WR':>5} | {'PnL':>9} | {'ROI':>7} | {'CAGR':>6} | "
        f"{'MaxDD':>6} | {'ROI/DD':>6} | {'Sharpe':>6} | {'PF':>5} | {'Liq':>3} | {'Mois+':>5}"
    )
    print(header)
    print(f"  {'-'*126}")
    for r in rows:
        ratio = r["roi"] / r["max_dd"] if r["max_dd"] > 0 else 0
        print(
            f"  {r['name']:28s} | {r['slots']:>5} | {r['alloc']:>4.0f}% | {r['leverage']:>2}x | "
            f"{r['pos_size']:>5.0f}$ | {r['positions']:>6} | {r['win_rate']:>4.1f}% | "
            f"{r['pnl']:>+8.1f}$ | {r['roi']:>+6.1f}% | {r['cagr']:>+5.1f}% | "
            f"{r['max_dd']:>5.2f}% | {ratio:>5.1f}x | {r['sharpe']:>6.2f} | {r['pf']:>5.2f} | "
            f"{r['liquidations']:>3} | {r['monthly_pos']:>2}/{r['monthly_tot']}"
        )
    print(f"  {'-'*126}")


if __name__ == "__main__":
    main()
