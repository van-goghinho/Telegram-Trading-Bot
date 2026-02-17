"""Compare static allocations vs dynamic allocation with $250 starting capital."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
INITIAL_CAPITAL = 250.0


def run_one(label: str, config: BacktestConfig) -> dict:
    result, portfolio = run_backtest(str(DB_PATH), config)
    metrics = calculate_metrics(portfolio, config.initial_capital)
    return {
        "label": label,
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
        "final_capital": metrics.final_capital,
        "elapsed": result.elapsed_seconds,
    }


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found.")
        return

    configs = [
        ("Static 0.5%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=0.5)),
        ("Static 1.0%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=1.0)),
        ("Static 1.5%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=1.5)),
        ("Static 2.0%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=2.0)),
        ("Static 2.5%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=2.5)),
        ("Static 3.0%", BacktestConfig(initial_capital=INITIAL_CAPITAL, allocation_pct=3.0)),
        ("Dynamic 1.5-2%", BacktestConfig(
            initial_capital=INITIAL_CAPITAL,
            dynamic_allocation=True,
            alloc_min_pct=1.5,
            alloc_max_pct=2.0,
        )),
    ]

    results = []
    for label, config in configs:
        print(f"Running: {label} ...")
        r = run_one(label, config)
        results.append(r)
        print(f"  Done in {r['elapsed']:.1f}s — ROI: {r['roi_pct']:+.2f}%, DD: {r['max_dd_pct']:.2f}%")

    # Print comparison table
    print(f"\n\n{'='*130}")
    print(f"COMPARATIVE TABLE — Capital initial: {INITIAL_CAPITAL:.0f}$ USDT")
    print(f"{'='*130}")

    header = (
        f"{'Config':<16} | {'Pos.':>6} | {'Win%':>6} | {'PnL (USDT)':>11} | "
        f"{'ROI':>8} | {'CAGR':>7} | {'Max DD':>7} | {'Sharpe':>7} | "
        f"{'Sortino':>8} | {'PF':>5} | {'Expect.':>8} | {'Final $':>9} | {'Cap.Ign':>7}"
    )
    print(header)
    print("-" * 130)

    for r in results:
        line = (
            f"{r['label']:<16} | {r['positions']:>6} | {r['win_rate']:>5.1f}% | "
            f"{r['total_pnl']:>+10.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
            f"{r['max_dd_pct']:>6.2f}% | {r['sharpe']:>7.2f} | {r['sortino']:>8.2f} | "
            f"{r['profit_factor']:>5.2f} | {r['expectancy']:>+7.4f} | "
            f"{r['final_capital']:>8.2f} | {r['ignored_capital']:>7}"
        )
        print(line)

    print("=" * 130)

    # Highlight dynamic vs best static
    dynamic = next(r for r in results if "Dynamic" in r["label"])
    statics = [r for r in results if "Static" in r["label"]]
    best_static_roi = max(statics, key=lambda r: r["roi_pct"])

    print(f"\n{'='*70}")
    print("DYNAMIC vs BEST STATIC")
    print(f"{'='*70}")
    print(f"  Dynamic 1.5-2%:   ROI={dynamic['roi_pct']:+.2f}%  DD={dynamic['max_dd_pct']:.2f}%  Final={dynamic['final_capital']:.2f}$")
    print(f"  Best static ROI:  {best_static_roi['label']}  ROI={best_static_roi['roi_pct']:+.2f}%  DD={best_static_roi['max_dd_pct']:.2f}%  Final={best_static_roi['final_capital']:.2f}$")

    # Compare dynamic vs static 1.5% and 2.0%
    s15 = next(r for r in results if r["label"] == "Static 1.5%")
    s20 = next(r for r in results if r["label"] == "Static 2.0%")
    print(f"\n  Dynamic vs Static 1.5%:  ROI {dynamic['roi_pct'] - s15['roi_pct']:+.2f}pp  |  DD {dynamic['max_dd_pct'] - s15['max_dd_pct']:+.2f}pp")
    print(f"  Dynamic vs Static 2.0%:  ROI {dynamic['roi_pct'] - s20['roi_pct']:+.2f}pp  |  DD {dynamic['max_dd_pct'] - s20['max_dd_pct']:+.2f}pp")


if __name__ == "__main__":
    main()
