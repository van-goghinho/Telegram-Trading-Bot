"""Compare slot-based sizing strategies: align allocation with max positions.

The key insight: with limited slots, idle cash drags ROI down.
Solution: allocation = ~100% / max_slots so capital stays fully deployed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
TRADING_FEE = 0.06
CAPITAL = 1_000

SCENARIOS = [
    # (name, max_positions, allocation_pct)
    ("Baseline 1%", 0, 1.0),
    ("A: Aggressif", 10, 10.0),
    ("B: Equilibré", 20, 5.0),
    ("C: Sniper", 5, 20.0),
    # Variantes pour affiner
    ("D: Sniper+", 5, 18.0),
    ("E: Aggressif+", 10, 9.0),
    ("F: Large", 15, 6.5),
]


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    results = []

    for name, slots, alloc in SCENARIOS:
        print(f"\nRunning: {name} (slots={slots or 'unlimited'}, alloc={alloc}%, cap=${CAPITAL}) ...")

        config = BacktestConfig(
            initial_capital=CAPITAL,
            allocation_pct=alloc,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            ignore_duplicates=True,
            abandoned_timeout_days=30,
            skip_invalid_prices=True,
            trading_fee_pct=TRADING_FEE,
            max_open_positions=slots,
        )

        result, portfolio = run_backtest(str(DB_PATH), config)
        metrics = calculate_metrics(portfolio, config.initial_capital)

        pos_size = CAPITAL * (alloc / 100.0)
        max_deployed = pos_size * (slots if slots > 0 else 485)
        deploy_pct = min(max_deployed / CAPITAL * 100, 100)

        results.append({
            "name": name,
            "slots": slots,
            "alloc": alloc,
            "positions": result.positions_opened,
            "ignored_slots": result.signals_ignored_max_positions,
            "ignored_capital": result.signals_ignored_capital,
            "win_rate": metrics.win_rate,
            "total_pnl": metrics.total_pnl,
            "roi_pct": metrics.roi_pct,
            "cagr": metrics.cagr,
            "max_dd_pct": metrics.max_drawdown_pct,
            "sharpe": metrics.sharpe_ratio,
            "sortino": metrics.sortino_ratio,
            "profit_factor": metrics.profit_factor,
            "expectancy": metrics.expectancy,
            "avg_pnl": metrics.total_pnl / result.positions_opened if result.positions_opened else 0,
            "pos_size": pos_size,
            "deploy_pct": deploy_pct,
            "final_capital": metrics.final_capital,
            "elapsed": result.elapsed_seconds,
        })

        print(f"  Trades: {result.positions_opened} | ROI: {metrics.roi_pct:+.2f}% | CAGR: {metrics.cagr:+.2f}%")
        print(f"  Max DD: {metrics.max_drawdown_pct:.2f}% | Sharpe: {metrics.sharpe_ratio:.2f} | PF: {metrics.profit_factor:.2f}")

    # Main table
    print("\n\n")
    print("=" * 145)
    print(f"SLOT-BASED SIZING COMPARISON (capital=${CAPITAL}, fee={TRADING_FEE}%)")
    print("=" * 145)

    header = (
        f"{'Scenario':>16} | {'Slots':>5} | {'Alloc':>5} | {'$/Pos':>6} | {'Deploy':>6} | "
        f"{'Trades':>6} | {'WR':>5} | {'PnL':>10} | {'ROI':>8} | {'CAGR':>7} | "
        f"{'MaxDD':>6} | {'Sharpe':>6} | {'Sortino':>7} | {'PF':>5} | "
        f"{'$/Trade':>8} | {'Final$':>8}"
    )
    print(header)
    print("-" * 145)

    for r in results:
        slots_str = "∞" if r["slots"] == 0 else str(r["slots"])
        line = (
            f"{r['name']:>16} | {slots_str:>5} | {r['alloc']:>4.1f}% | {r['pos_size']:>5.0f}$ | {r['deploy_pct']:>5.0f}% | "
            f"{r['positions']:>6} | {r['win_rate']:>4.1f}% | {r['total_pnl']:>+9.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
            f"{r['max_dd_pct']:>5.2f}% | {r['sharpe']:>6.2f} | {r['sortino']:>7.2f} | {r['profit_factor']:>5.2f} | "
            f"{r['avg_pnl']:>+7.3f} | {r['final_capital']:>7.0f}$"
        )
        print(line)

    print("=" * 145)

    # Winner analysis
    print("\n")
    print("RANKING BY ROI:")
    ranked = sorted(results, key=lambda r: r["roi_pct"], reverse=True)
    for i, r in enumerate(ranked, 1):
        print(f"  {i}. {r['name']:>16} — ROI {r['roi_pct']:+.2f}% | CAGR {r['cagr']:+.2f}% | MaxDD {r['max_dd_pct']:.2f}% | Sharpe {r['sharpe']:.2f}")

    print("\nRANKING BY RISK-ADJUSTED (ROI / MaxDD):")
    ranked_adj = sorted(results, key=lambda r: r["roi_pct"] / r["max_dd_pct"] if r["max_dd_pct"] > 0 else 0, reverse=True)
    for i, r in enumerate(ranked_adj, 1):
        ratio = r["roi_pct"] / r["max_dd_pct"] if r["max_dd_pct"] > 0 else 0
        print(f"  {i}. {r['name']:>16} — ROI/DD = {ratio:.1f}x | ROI {r['roi_pct']:+.2f}% | MaxDD {r['max_dd_pct']:.2f}%")

    print()


if __name__ == "__main__":
    main()
