"""Compare backtest results across different allocation percentages."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
ALLOCATIONS = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    results = []

    for alloc in ALLOCATIONS:
        print(f"\n{'='*60}")
        print(f"Running backtest with allocation = {alloc}%")
        print(f"{'='*60}")

        config = BacktestConfig(
            initial_capital=10_000,
            allocation_pct=alloc,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            ignore_duplicates=True,
            abandoned_timeout_days=30,
            skip_invalid_prices=True,
        )

        result, portfolio = run_backtest(str(DB_PATH), config)
        metrics = calculate_metrics(portfolio, config.initial_capital)

        results.append({
            "alloc": alloc,
            "positions": result.positions_opened,
            "win_rate": metrics.win_rate,
            "total_pnl": metrics.total_pnl,
            "roi_pct": metrics.roi_pct,
            "cagr": metrics.cagr,
            "max_dd_pct": metrics.max_drawdown_pct,
            "sharpe": metrics.sharpe_ratio,
            "sortino": metrics.sortino_ratio,
            "profit_factor": metrics.profit_factor,
            "expectancy": metrics.expectancy,
            "max_concurrent": metrics.max_concurrent_positions,
            "ignored_capital": result.signals_ignored_capital,
            "tp4": metrics.tp4_count,
            "sl_only": metrics.sl_only_count,
            "abandoned": metrics.abandoned_count,
            "final_capital": metrics.final_capital,
            "elapsed": result.elapsed_seconds,
        })

        print(f"  Positions: {result.positions_opened} | Win rate: {metrics.win_rate:.1f}%")
        print(f"  ROI: {metrics.roi_pct:+.2f}% | PnL: {metrics.total_pnl:+.2f} USDT")
        print(f"  Max DD: {metrics.max_drawdown_pct:.2f}% | Sharpe: {metrics.sharpe_ratio:.2f}")
        print(f"  Elapsed: {result.elapsed_seconds:.1f}s")

    # Print comparison table
    print("\n\n")
    print("=" * 120)
    print("COMPARATIVE TABLE — ALLOCATION LEVELS")
    print("=" * 120)

    header = (
        f"{'Alloc':>6} | {'Positions':>9} | {'Win Rate':>8} | {'Total PnL':>12} | "
        f"{'ROI':>8} | {'CAGR':>7} | {'Max DD':>7} | {'Sharpe':>7} | "
        f"{'Sortino':>8} | {'PF':>5} | {'Expect.':>9} | {'Max Conc':>8} | {'Cap.Ign':>7}"
    )
    print(header)
    print("-" * 120)

    for r in results:
        line = (
            f"{r['alloc']:>5.1f}% | {r['positions']:>9} | {r['win_rate']:>7.1f}% | "
            f"{r['total_pnl']:>+11.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
            f"{r['max_dd_pct']:>6.2f}% | {r['sharpe']:>7.2f} | {r['sortino']:>8.2f} | "
            f"{r['profit_factor']:>5.2f} | {r['expectancy']:>+8.4f} | {r['max_concurrent']:>8} | {r['ignored_capital']:>7}"
        )
        print(line)

    print("=" * 120)

    # Exit distribution comparison
    print("\n")
    print("=" * 90)
    print("EXIT DISTRIBUTION BY ALLOCATION")
    print("=" * 90)
    header2 = f"{'Alloc':>6} | {'TP4':>6} | {'SL only':>7} | {'Abandoned':>9} | {'Final Capital':>14} | {'Elapsed':>8}"
    print(header2)
    print("-" * 90)
    for r in results:
        line2 = (
            f"{r['alloc']:>5.1f}% | {r['tp4']:>6} | {r['sl_only']:>7} | "
            f"{r['abandoned']:>9} | {r['final_capital']:>13.2f} | {r['elapsed']:>7.1f}s"
        )
        print(line2)
    print("=" * 90)

    # Key insights
    print("\n")
    print("KEY INSIGHTS:")
    best_roi = max(results, key=lambda r: r["roi_pct"])
    best_sharpe = max(results, key=lambda r: r["sharpe"])
    lowest_dd = min(results, key=lambda r: r["max_dd_pct"])
    print(f"  Best ROI:         {best_roi['alloc']}% → {best_roi['roi_pct']:+.2f}%")
    print(f"  Best Sharpe:      {best_sharpe['alloc']}% → {best_sharpe['sharpe']:.2f}")
    print(f"  Lowest Max DD:    {lowest_dd['alloc']}% → {lowest_dd['max_dd_pct']:.2f}%")
    print(f"  ROI/DD ratio:     ", end="")
    for r in results:
        ratio = r["roi_pct"] / r["max_dd_pct"] if r["max_dd_pct"] > 0 else float("inf")
        print(f"{r['alloc']}%={ratio:.1f}  ", end="")
    print()


if __name__ == "__main__":
    main()
