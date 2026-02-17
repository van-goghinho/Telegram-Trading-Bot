"""Compare backtest results across different trading fee levels."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
FEE_LEVELS = [0.0, 0.04, 0.06, 0.08, 0.10]


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    results = []

    for fee in FEE_LEVELS:
        label = f"{fee:.2f}%" if fee > 0 else "0% (baseline)"
        print(f"\nRunning backtest with trading_fee = {label} ...")

        config = BacktestConfig(
            initial_capital=10_000,
            allocation_pct=1.0,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            ignore_duplicates=True,
            abandoned_timeout_days=30,
            skip_invalid_prices=True,
            trading_fee_pct=fee,
        )

        result, portfolio = run_backtest(str(DB_PATH), config)
        metrics = calculate_metrics(portfolio, config.initial_capital)

        results.append({
            "fee": fee,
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
            "final_capital": metrics.final_capital,
            "elapsed": result.elapsed_seconds,
        })

        print(f"  ROI: {metrics.roi_pct:+.2f}% | CAGR: {metrics.cagr:+.2f}% | Max DD: {metrics.max_drawdown_pct:.2f}%")

    # Comparison table
    print("\n\n")
    print("=" * 115)
    print("COMPARATIVE TABLE — TRADING FEE IMPACT (allocation = 1.0%)")
    print("=" * 115)

    header = (
        f"{'Fee':>15} | {'Positions':>9} | {'Win Rate':>8} | {'Total PnL':>12} | "
        f"{'ROI':>8} | {'CAGR':>7} | {'Max DD':>7} | {'Sharpe':>7} | "
        f"{'Sortino':>8} | {'PF':>5} | {'Final Cap.':>12}"
    )
    print(header)
    print("-" * 115)

    for r in results:
        line = (
            f"{r['label']:>15} | {r['positions']:>9} | {r['win_rate']:>7.1f}% | "
            f"{r['total_pnl']:>+11.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
            f"{r['max_dd_pct']:>6.2f}% | {r['sharpe']:>7.2f} | {r['sortino']:>8.2f} | "
            f"{r['profit_factor']:>5.2f} | {r['final_capital']:>11.2f}"
        )
        print(line)

    print("=" * 115)

    # Impact summary
    baseline = results[0]
    print("\nIMPACT vs BASELINE (0% fees):")
    print("-" * 70)
    for r in results[1:]:
        roi_diff = r["roi_pct"] - baseline["roi_pct"]
        cagr_diff = r["cagr"] - baseline["cagr"]
        pnl_diff = r["total_pnl"] - baseline["total_pnl"]
        print(
            f"  Fee {r['fee']:.2f}%: ROI {roi_diff:+.2f}pp | "
            f"CAGR {cagr_diff:+.2f}pp | PnL {pnl_diff:+.2f} USDT"
        )

    print()


if __name__ == "__main__":
    main()
