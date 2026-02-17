"""Stress-test leverage on Profile B (Standard Sécurisé: 10 slots, 8% alloc).

Tests 1x through 50x leverage with liquidation logic and 0.06% taker fees.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")

# Profile B: Standard Sécurisé
SLOTS = 10
ALLOC = 8.0
TRADING_FEE = 0.06
CAPITAL = 1_000

LEVERAGES = [1, 2, 5, 10, 20, 50]


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    results = []

    for lev in LEVERAGES:
        print(f"  Leverage {lev}x ...")

        config = BacktestConfig(
            initial_capital=CAPITAL,
            allocation_pct=ALLOC,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            ignore_duplicates=True,
            abandoned_timeout_days=30,
            skip_invalid_prices=True,
            trading_fee_pct=TRADING_FEE,
            max_open_positions=SLOTS,
            leverage=lev,
        )

        result, portfolio = run_backtest(str(DB_PATH), config)
        metrics = calculate_metrics(portfolio, config.initial_capital)

        # Count liquidations from exit reasons
        liq_count = result.positions_liquidated
        liq_pct = (liq_count / result.positions_opened * 100) if result.positions_opened else 0

        results.append({
            "leverage": lev,
            "positions": result.positions_opened,
            "win_rate": metrics.win_rate,
            "total_pnl": metrics.total_pnl,
            "roi_pct": metrics.roi_pct,
            "cagr": metrics.cagr,
            "max_dd_pct": metrics.max_drawdown_pct,
            "sharpe": metrics.sharpe_ratio,
            "sortino": metrics.sortino_ratio,
            "profit_factor": metrics.profit_factor,
            "liquidations": liq_count,
            "liq_pct": liq_pct,
            "avg_pnl": metrics.total_pnl / result.positions_opened if result.positions_opened else 0,
            "final_capital": metrics.final_capital,
        })

        print(f"    ROI: {metrics.roi_pct:+.2f}% | MaxDD: {metrics.max_drawdown_pct:.2f}% | Liquidations: {liq_count} ({liq_pct:.1f}%)")

    # Main table
    print(f"\n\n{'='*140}")
    print(f"LEVERAGE STRESS TEST — Profile B (slots={SLOTS}, alloc={ALLOC}%, fee={TRADING_FEE}%, capital=${CAPITAL})")
    print(f"{'='*140}")

    header = (
        f"{'Lever':>6} | {'Trades':>6} | {'WR':>5} | {'PnL ($)':>10} | {'ROI':>8} | {'CAGR':>7} | "
        f"{'MaxDD':>7} | {'Sharpe':>6} | {'Sortino':>7} | {'PF':>5} | "
        f"{'Liq#':>5} | {'Liq%':>6} | {'$/Trade':>8} | {'Final$':>8}"
    )
    print(header)
    print("-" * 140)

    for r in results:
        line = (
            f"{r['leverage']:>5}x | {r['positions']:>6} | {r['win_rate']:>4.1f}% | {r['total_pnl']:>+9.2f} | "
            f"{r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | {r['max_dd_pct']:>6.2f}% | "
            f"{r['sharpe']:>6.2f} | {r['sortino']:>7.2f} | {r['profit_factor']:>5.2f} | "
            f"{r['liquidations']:>5} | {r['liq_pct']:>5.1f}% | {r['avg_pnl']:>+7.3f} | {r['final_capital']:>7.0f}$"
        )
        print(line)

    print(f"{'='*140}")

    # Liquidation analysis
    print(f"\n{'='*80}")
    print("LIQUIDATION ANALYSIS")
    print(f"{'='*80}")
    for r in results:
        if r["leverage"] > 1:
            liq_price_example = 50000 * (1 - 1/r["leverage"])
            print(
                f"  {r['leverage']:>3}x: Liq price = entry * {1-1/r['leverage']:.2f} "
                f"(ex: $50k → ${liq_price_example:,.0f}) | "
                f"{r['liquidations']} liquidations ({r['liq_pct']:.1f}% of trades)"
            )

    # ROI progression
    print(f"\n{'='*80}")
    print("ROI vs RISK PROGRESSION")
    print(f"{'='*80}")
    base = results[0]
    for r in results:
        roi_mult = r["roi_pct"] / base["roi_pct"] if base["roi_pct"] != 0 else 0
        dd_mult = r["max_dd_pct"] / base["max_dd_pct"] if base["max_dd_pct"] != 0 else 0
        efficiency = roi_mult / dd_mult if dd_mult != 0 else 0
        print(
            f"  {r['leverage']:>3}x: ROI {roi_mult:.1f}x baseline | DD {dd_mult:.1f}x baseline | "
            f"Efficiency (ROI_mult/DD_mult): {efficiency:.2f}"
        )

    print()


if __name__ == "__main__":
    main()
