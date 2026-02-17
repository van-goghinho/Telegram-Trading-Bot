"""Compare backtest results across different max_open_positions constraints.

Simulates realistic capital constraints: with limited slots, the bot must
skip signals when fully invested, changing the trade selection and ROI.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")

# 0 = unlimited (current baseline), then realistic constraints
SLOT_LIMITS = [0, 50, 20, 10, 5]
TRADING_FEE = 0.06  # Standard taker fee


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    results = []

    for slots in SLOT_LIMITS:
        label = "Unlimited" if slots == 0 else f"Max {slots}"
        print(f"\nRunning backtest: {label} positions (fee={TRADING_FEE}%) ...")

        config = BacktestConfig(
            initial_capital=10_000,
            allocation_pct=1.0,
            tp_exit_pcts=[25.0, 25.0, 25.0, 25.0],
            ignore_duplicates=True,
            abandoned_timeout_days=30,
            skip_invalid_prices=True,
            trading_fee_pct=TRADING_FEE,
            max_open_positions=slots,
        )

        result, portfolio = run_backtest(str(DB_PATH), config)
        metrics = calculate_metrics(portfolio, config.initial_capital)

        results.append({
            "slots": slots,
            "label": label,
            "positions": result.positions_opened,
            "ignored_slots": result.signals_ignored_max_positions,
            "ignored_capital": result.signals_ignored_capital,
            "ignored_dup": result.signals_ignored_duplicate,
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
            "avg_pnl_per_trade": metrics.total_pnl / result.positions_opened if result.positions_opened else 0,
            "tp4": metrics.tp4_count,
            "sl_only": metrics.sl_only_count,
            "abandoned": metrics.abandoned_count,
            "final_capital": metrics.final_capital,
            "elapsed": result.elapsed_seconds,
        })

        print(f"  Opened: {result.positions_opened} | Ignored (slots): {result.signals_ignored_max_positions}")
        print(f"  ROI: {metrics.roi_pct:+.2f}% | CAGR: {metrics.cagr:+.2f}% | Max DD: {metrics.max_drawdown_pct:.2f}%")

    # Main comparison table
    print("\n\n")
    print("=" * 130)
    print(f"COMPARATIVE TABLE — MAX OPEN POSITIONS (fee={TRADING_FEE}%, alloc=1.0%)")
    print("=" * 130)

    header = (
        f"{'Constraint':>10} | {'Opened':>7} | {'Ign.Slot':>8} | {'Ign.Cap':>7} | "
        f"{'WinRate':>7} | {'PnL':>11} | {'ROI':>8} | {'CAGR':>7} | "
        f"{'MaxDD':>6} | {'Sharpe':>7} | {'Sortino':>8} | {'PF':>5} | "
        f"{'$/Trade':>8} | {'MaxConc':>7}"
    )
    print(header)
    print("-" * 130)

    for r in results:
        line = (
            f"{r['label']:>10} | {r['positions']:>7} | {r['ignored_slots']:>8} | {r['ignored_capital']:>7} | "
            f"{r['win_rate']:>6.1f}% | {r['total_pnl']:>+10.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
            f"{r['max_dd_pct']:>5.2f}% | {r['sharpe']:>7.2f} | {r['sortino']:>8.2f} | {r['profit_factor']:>5.2f} | "
            f"{r['avg_pnl_per_trade']:>+7.3f} | {r['max_concurrent']:>7}"
        )
        print(line)

    print("=" * 130)

    # Exit distribution
    print("\n")
    print("=" * 80)
    print("EXIT DISTRIBUTION BY CONSTRAINT")
    print("=" * 80)
    header2 = f"{'Constraint':>10} | {'TP4':>6} | {'SL only':>7} | {'Abandoned':>9} | {'Final Capital':>14}"
    print(header2)
    print("-" * 80)
    for r in results:
        line2 = (
            f"{r['label']:>10} | {r['tp4']:>6} | {r['sl_only']:>7} | "
            f"{r['abandoned']:>9} | {r['final_capital']:>13.2f}"
        )
        print(line2)
    print("=" * 80)

    # Key insights
    print("\n")
    print("KEY INSIGHTS:")
    baseline = results[0]
    print(f"  Baseline (unlimited): {baseline['positions']} trades, ROI {baseline['roi_pct']:+.2f}%, ${baseline['avg_pnl_per_trade']:+.3f}/trade")
    print()
    for r in results[1:]:
        pct_trades = (r["positions"] / baseline["positions"] * 100) if baseline["positions"] else 0
        roi_diff = r["roi_pct"] - baseline["roi_pct"]
        print(
            f"  {r['label']:>6}: {r['positions']} trades ({pct_trades:.0f}% of baseline) | "
            f"ROI {r['roi_pct']:+.2f}% ({roi_diff:+.2f}pp) | "
            f"${r['avg_pnl_per_trade']:+.3f}/trade | "
            f"Sharpe {r['sharpe']:.2f}"
        )

    # Capital sizing insight
    print("\n")
    print("CAPITAL SIZING INSIGHT:")
    print("-" * 70)
    for r in results[1:]:
        if r["slots"] > 0:
            # With 1% allocation, each position uses 1% of available capital
            # Min order ~5-10 USDT on Binance
            min_cap_5 = r["slots"] * 5 / 0.01  # $5 min per order, 1% alloc
            min_cap_10 = r["slots"] * 10 / 0.01
            print(
                f"  {r['label']:>6}: needs ~${r['slots'] * 100:,} capital "
                f"(for ${100:.0f}/position at 1% alloc)"
            )

    print()


if __name__ == "__main__":
    main()
