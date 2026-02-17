"""Backtest comparison: All pairs vs Hyperliquid-only pairs.

Uses Profil B (Standard Sécurisé) + 2x leverage as the reference config.
Fetches live Hyperliquid pair list from API.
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

# Profil B "Standard Sécurisé" + 2x
PROFIL_B_2X = BacktestConfig(
    initial_capital=1_000,
    allocation_pct=8.0,
    max_open_positions=10,
    tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
    ignore_duplicates=True,
    abandoned_timeout_days=30,
    skip_invalid_prices=True,
    trading_fee_pct=0.06,
    leverage=2,
)


def fetch_hyperliquid_pairs() -> set[str]:
    """Fetch all perp pairs from Hyperliquid API."""
    url = "https://api.hyperliquid.xyz/info"
    payload = json.dumps({"type": "meta"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx) as resp:
        data = json.loads(resp.read())
    return {item["name"].upper() + "USDT" for item in data["universe"]}


def print_metrics(label: str, result, metrics):
    print(f"\n{'='*70}")
    print(f"  {label}")
    print(f"{'='*70}")
    print(f"  Positions ouvertes   : {result.positions_opened:>8}")
    print(f"  Ignorées (doublon)   : {result.signals_ignored_duplicate:>8}")
    print(f"  Ignorées (slots)     : {result.signals_ignored_max_positions:>8}")
    print(f"  Ignorées (capital)   : {result.signals_ignored_capital:>8}")
    print(f"  Liquidations         : {result.positions_liquidated:>8}")
    print(f"  ---")
    print(f"  Win rate             : {metrics.win_rate:>7.1f}%")
    print(f"  Profit factor        : {metrics.profit_factor:>7.2f}")
    print(f"  Expectancy           : {metrics.expectancy:>+7.2f} USDT/trade")
    print(f"  Total PnL            : {metrics.total_pnl:>+10.2f} USDT")
    print(f"  ROI                  : {metrics.roi_pct:>+7.2f}%")
    print(f"  CAGR                 : {metrics.cagr:>+7.2f}%")
    print(f"  Max Drawdown         : {metrics.max_drawdown_pct:>7.2f}%")
    print(f"  Sharpe               : {metrics.sharpe_ratio:>7.2f}")
    print(f"  Sortino              : {metrics.sortino_ratio:>7.2f}")
    print(f"  Final capital        : {metrics.final_capital:>10.2f} USDT")

    # Monthly breakdown
    if metrics.monthly_returns:
        print(f"\n  Mois profitables     : {sum(1 for r in metrics.monthly_returns.values() if r > 0)}/{len(metrics.monthly_returns)}")
        print(f"  Pire mois            : {min(metrics.monthly_returns.values()):>+.2f} USDT")
        print(f"  Meilleur mois        : {max(metrics.monthly_returns.values()):>+.2f} USDT")


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found.")
        return

    print("Fetching Hyperliquid pairs...")
    hl_pairs = fetch_hyperliquid_pairs()
    print(f"  {len(hl_pairs)} USDT perp pairs on Hyperliquid\n")

    config = PROFIL_B_2X
    print(f"Config: Profil B Standard Sécurisé + 2x")
    print(f"  Capital: ${config.initial_capital:,} | Slots: {config.max_open_positions} | "
          f"Alloc: {config.allocation_pct}% | Leverage: {config.leverage}x | Fee: {config.trading_fee_pct}%")

    # --- Run 1: All pairs ---
    print("\n\nRunning backtest: ALL PAIRS...")
    result_all, portfolio_all = run_backtest(str(DB_PATH), config)
    metrics_all = calculate_metrics(portfolio_all, config.initial_capital)
    print_metrics("TOUTES LES PAIRES (référence)", result_all, metrics_all)

    # --- Run 2: Hyperliquid only ---
    print("\n\nRunning backtest: HYPERLIQUID ONLY...")
    result_hl, portfolio_hl = run_backtest(str(DB_PATH), config, allowed_pairs=hl_pairs)
    metrics_hl = calculate_metrics(portfolio_hl, config.initial_capital)
    print_metrics(f"HYPERLIQUID ONLY ({len(hl_pairs)} paires)", result_hl, metrics_hl)

    # --- Comparison ---
    print(f"\n\n{'='*70}")
    print(f"  COMPARAISON DIRECTE")
    print(f"{'='*70}")
    print(f"  {'Métrique':25s} | {'All Pairs':>12} | {'Hyperliquid':>12} | {'Delta':>10}")
    print(f"  {'-'*65}")

    comparisons = [
        ("Positions ouvertes", result_all.positions_opened, result_hl.positions_opened, "d"),
        ("Win rate (%)", metrics_all.win_rate, metrics_hl.win_rate, "f1"),
        ("Profit factor", metrics_all.profit_factor, metrics_hl.profit_factor, "f2"),
        ("Total PnL (USDT)", metrics_all.total_pnl, metrics_hl.total_pnl, "f2"),
        ("ROI (%)", metrics_all.roi_pct, metrics_hl.roi_pct, "f2"),
        ("CAGR (%)", metrics_all.cagr, metrics_hl.cagr, "f2"),
        ("Max Drawdown (%)", metrics_all.max_drawdown_pct, metrics_hl.max_drawdown_pct, "f2"),
        ("Sharpe", metrics_all.sharpe_ratio, metrics_hl.sharpe_ratio, "f2"),
        ("Sortino", metrics_all.sortino_ratio, metrics_hl.sortino_ratio, "f2"),
        ("Liquidations", result_all.positions_liquidated, result_hl.positions_liquidated, "d"),
    ]

    for label, v_all, v_hl, fmt in comparisons:
        delta = v_hl - v_all
        if fmt == "d":
            print(f"  {label:25s} | {v_all:>12d} | {v_hl:>12d} | {delta:>+10d}")
        elif fmt == "f1":
            print(f"  {label:25s} | {v_all:>11.1f}% | {v_hl:>11.1f}% | {delta:>+9.1f}%")
        elif fmt == "f2":
            print(f"  {label:25s} | {v_all:>12.2f} | {v_hl:>12.2f} | {delta:>+10.2f}")

    ratio = metrics_hl.roi_pct / metrics_all.roi_pct * 100 if metrics_all.roi_pct else 0
    print(f"\n  ROI Hyperliquid = {ratio:.0f}% du ROI toutes paires")
    print(f"{'='*70}")


if __name__ == "__main__":
    main()
