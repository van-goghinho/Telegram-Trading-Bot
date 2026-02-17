"""Stress test: 3 portfolio profiles with 80% capital at risk (20% cash reserve).

Sniper (5 slots, 16%), Standard (10 slots, 8%), Fonds (20 slots, 4%).
All net of 0.06% taker fees.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.engine import run_backtest
from src.analysis.metrics import calculate_metrics
from src.config import BacktestConfig

DB_PATH = Path("data/output/parsed.db")
TRADING_FEE = 0.06

SCENARIOS = [
    # (name, max_positions, allocation_pct)
    ("A: Sniper Sécurisé", 5, 16.0),
    ("B: Standard Sécurisé", 10, 8.0),
    ("C: Fonds de Protection", 20, 4.0),
]

CAPITALS = [1_000, 3_000, 5_000, 10_000]


def main():
    if not DB_PATH.exists():
        print(f"ERROR: {DB_PATH} not found. Run the parser first.")
        return

    # Run all combinations
    all_results = []

    for capital in CAPITALS:
        for name, slots, alloc in SCENARIOS:
            print(f"  {name} | cap=${capital} | slots={slots} | alloc={alloc}% ...")

            config = BacktestConfig(
                initial_capital=capital,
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

            pos_size = capital * (alloc / 100.0)

            all_results.append({
                "name": name,
                "capital": capital,
                "slots": slots,
                "alloc": alloc,
                "pos_size": pos_size,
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
                "final_capital": metrics.final_capital,
            })

    # ── Main table per capital level ──
    for capital in CAPITALS:
        rows = [r for r in all_results if r["capital"] == capital]
        print(f"\n{'='*120}")
        print(f"CAPITAL = ${capital:,} | Cash Reserve = 20% (${capital*0.2:,.0f}) | Capital at Risk = ${capital*0.8:,.0f} | Fee = {TRADING_FEE}%")
        print(f"{'='*120}")

        header = (
            f"{'Profil':>24} | {'Slots':>5} | {'Alloc':>5} | {'$/Pos':>6} | "
            f"{'Trades':>6} | {'WR':>5} | {'PnL ($)':>10} | {'ROI':>8} | {'CAGR':>7} | "
            f"{'MaxDD':>6} | {'Sharpe':>6} | {'Sortino':>7} | {'PF':>5} | {'Final $':>9}"
        )
        print(header)
        print("-" * 120)

        for r in rows:
            line = (
                f"{r['name']:>24} | {r['slots']:>5} | {r['alloc']:>4.1f}% | {r['pos_size']:>5.0f}$ | "
                f"{r['positions']:>6} | {r['win_rate']:>4.1f}% | {r['total_pnl']:>+9.2f} | {r['roi_pct']:>+7.2f}% | {r['cagr']:>+6.2f}% | "
                f"{r['max_dd_pct']:>5.2f}% | {r['sharpe']:>6.2f} | {r['sortino']:>7.2f} | {r['profit_factor']:>5.2f} | {r['final_capital']:>8.0f}$"
            )
            print(line)
        print(f"{'='*120}")

    # ── Cross-capital summary for each profile ──
    print(f"\n\n{'='*100}")
    print("CROSS-CAPITAL SUMMARY — ROI & DRAWDOWN BY PROFILE")
    print(f"{'='*100}")

    header2 = f"{'Capital':>8} | "
    for name, _, _ in SCENARIOS:
        header2 += f"{'ROI':>7} {'CAGR':>7} {'MaxDD':>6} {'Sharpe':>6} | "
    print(f"{'':>8} | ", end="")
    for name, _, _ in SCENARIOS:
        short = name.split(":")[1].strip()[:14]
        print(f"{short:^28} | ", end="")
    print()
    print(f"{'Capital':>8} | ", end="")
    for _ in SCENARIOS:
        print(f"{'ROI':>7} {'CAGR':>7} {'MaxDD':>6} {'Sharpe':>6} | ", end="")
    print()
    print("-" * 100)

    for capital in CAPITALS:
        line = f"${capital:>6,} | "
        for name, _, _ in SCENARIOS:
            r = next(x for x in all_results if x["capital"] == capital and x["name"] == name)
            line += f"{r['roi_pct']:>+6.1f}% {r['cagr']:>+6.1f}% {r['max_dd_pct']:>5.2f}% {r['sharpe']:>6.2f} | "
        print(line)
    print(f"{'='*100}")

    # ── Verdict ──
    print("\n")
    print("=" * 80)
    print("VERDICT")
    print("=" * 80)

    # Use $1000 as reference
    ref = {r["name"]: r for r in all_results if r["capital"] == 1_000}
    a = ref["A: Sniper Sécurisé"]
    b = ref["B: Standard Sécurisé"]
    c = ref["C: Fonds de Protection"]

    print(f"\nSur $1,000 (référence) :")
    print(f"  A (Sniper)   : ROI {a['roi_pct']:+.1f}% | CAGR {a['cagr']:+.1f}% | MaxDD {a['max_dd_pct']:.2f}% | Sharpe {a['sharpe']:.2f} | {a['positions']} trades | ${a['pos_size']:.0f}/pos")
    print(f"  B (Standard) : ROI {b['roi_pct']:+.1f}% | CAGR {b['cagr']:+.1f}% | MaxDD {b['max_dd_pct']:.2f}% | Sharpe {b['sharpe']:.2f} | {b['positions']} trades | ${b['pos_size']:.0f}/pos")
    print(f"  C (Fonds)    : ROI {c['roi_pct']:+.1f}% | CAGR {c['cagr']:+.1f}% | MaxDD {c['max_dd_pct']:.2f}% | Sharpe {c['sharpe']:.2f} | {c['positions']} trades | ${c['pos_size']:.0f}/pos")

    # ROI/DD ratio
    print(f"\n  Risk-adjusted (ROI/MaxDD) :")
    for label, r in [("A", a), ("B", b), ("C", c)]:
        ratio = r["roi_pct"] / r["max_dd_pct"] if r["max_dd_pct"] > 0 else 0
        print(f"    {label}: {ratio:.1f}x")

    print()


if __name__ == "__main__":
    main()
