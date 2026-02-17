"""Plotly dashboard generation from backtest results."""

from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.analysis.metrics import PerformanceMetrics
from src.backtest.portfolio import Portfolio


def generate_dashboards(
    portfolio: Portfolio,
    metrics: PerformanceMetrics,
    output_dir: str | Path,
    run_name: str = "backtest",
) -> list[str]:
    """Generate all HTML dashboards. Returns list of file paths created."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = []
    files.append(_dashboard_overview(portfolio, metrics, output_dir, run_name))
    files.append(_dashboard_trades(portfolio, metrics, output_dir, run_name))
    files.append(_dashboard_risk(portfolio, metrics, output_dir, run_name))
    return files


def _dashboard_overview(
    portfolio: Portfolio,
    metrics: PerformanceMetrics,
    output_dir: Path,
    run_name: str,
) -> str:
    """Dashboard 1: Equity curve, drawdown, win/loss pie, PnL distribution, monthly returns."""
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            "Equity Curve", "Drawdown",
            "Win / Loss Distribution", "PnL Distribution per Trade",
            "Monthly Returns", "TP Level Distribution",
        ),
        specs=[
            [{"type": "scatter"}, {"type": "scatter"}],
            [{"type": "pie"}, {"type": "histogram"}],
            [{"type": "bar"}, {"type": "bar"}],
        ],
        vertical_spacing=0.08,
        horizontal_spacing=0.08,
    )

    # Equity curve
    if portfolio.equity_curve:
        timestamps = [s.timestamp for s in portfolio.equity_curve]
        capitals = [s.total_capital for s in portfolio.equity_curve]
        fig.add_trace(
            go.Scatter(x=timestamps, y=capitals, mode="lines", name="Equity",
                       line=dict(color="#2ecc71", width=1.5)),
            row=1, col=1,
        )

        # Drawdown
        peak = capitals[0]
        drawdowns = []
        for c in capitals:
            peak = max(peak, c)
            dd_pct = ((c - peak) / peak) * 100 if peak > 0 else 0
            drawdowns.append(dd_pct)
        fig.add_trace(
            go.Scatter(x=timestamps, y=drawdowns, fill="tozeroy", name="Drawdown %",
                       line=dict(color="#e74c3c", width=1), fillcolor="rgba(231,76,60,0.3)"),
            row=1, col=2,
        )

    # Win/Loss pie
    fig.add_trace(
        go.Pie(
            labels=["Wins", "Losses", "Neutral"],
            values=[metrics.total_wins, metrics.total_losses, metrics.total_neutral],
            marker_colors=["#2ecc71", "#e74c3c", "#95a5a6"],
            textinfo="label+value+percent",
        ),
        row=2, col=1,
    )

    # PnL distribution
    pnls = [p.total_pnl for p in portfolio.closed_positions if p.total_pnl != 0]
    if pnls:
        fig.add_trace(
            go.Histogram(x=pnls, nbinsx=50, name="PnL",
                         marker_color="#3498db"),
            row=2, col=2,
        )

    # Monthly returns
    if metrics.monthly_returns:
        months = sorted(metrics.monthly_returns.keys())
        values = [metrics.monthly_returns[m] for m in months]
        colors = ["#2ecc71" if v >= 0 else "#e74c3c" for v in values]
        fig.add_trace(
            go.Bar(x=months, y=values, name="Monthly PnL",
                   marker_color=colors),
            row=3, col=1,
        )

    # TP level distribution
    tp_labels = ["TP1 only", "TP2", "TP3", "TP4 (full)", "SL only", "Abandoned"]
    tp_values = [metrics.tp1_count, metrics.tp2_count, metrics.tp3_count,
                 metrics.tp4_count, metrics.sl_only_count, metrics.abandoned_count]
    tp_colors = ["#f39c12", "#e67e22", "#d35400", "#2ecc71", "#e74c3c", "#95a5a6"]
    fig.add_trace(
        go.Bar(x=tp_labels, y=tp_values, name="Exit Type",
               marker_color=tp_colors),
        row=3, col=2,
    )

    fig.update_layout(
        title_text=f"Overview — {run_name}",
        height=1000,
        showlegend=False,
        template="plotly_dark",
    )

    path = str(output_dir / f"{run_name}_overview.html")
    fig.write_html(path)
    return path


def _dashboard_trades(
    portfolio: Portfolio,
    metrics: PerformanceMetrics,
    output_dir: Path,
    run_name: str,
) -> str:
    """Dashboard 2: Top/bottom pairs, trade duration, TP progression."""
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            "Top 10 Pairs by PnL", "Bottom 10 Pairs by PnL",
            "Trade Duration Distribution", "Cumulative PnL Over Time",
        ),
        vertical_spacing=0.12,
        horizontal_spacing=0.08,
    )

    # Top pairs
    if metrics.top_pairs:
        pairs = [f"{p[0]} ({p[2]})" for p in metrics.top_pairs[:10]]
        pnls = [p[1] for p in metrics.top_pairs[:10]]
        fig.add_trace(
            go.Bar(x=pnls, y=pairs, orientation="h", name="Top",
                   marker_color="#2ecc71"),
            row=1, col=1,
        )

    # Bottom pairs
    if metrics.bottom_pairs:
        pairs = [f"{p[0]} ({p[2]})" for p in metrics.bottom_pairs[:10]]
        pnls = [p[1] for p in metrics.bottom_pairs[:10]]
        fig.add_trace(
            go.Bar(x=pnls, y=pairs, orientation="h", name="Bottom",
                   marker_color="#e74c3c"),
            row=1, col=2,
        )

    # Trade duration histogram
    durations = []
    for p in portfolio.closed_positions:
        if p.close_timestamp and p.open_timestamp:
            hours = (p.close_timestamp - p.open_timestamp).total_seconds() / 3600
            durations.append(min(hours, 720))  # Cap at 30 days for viz
    if durations:
        fig.add_trace(
            go.Histogram(x=durations, nbinsx=50, name="Duration (h)",
                         marker_color="#9b59b6"),
            row=2, col=1,
        )

    # Cumulative PnL
    sorted_pos = sorted(
        [p for p in portfolio.closed_positions if p.close_timestamp],
        key=lambda p: p.close_timestamp,
    )
    if sorted_pos:
        cum_pnl = []
        running = 0.0
        times = []
        for p in sorted_pos:
            running += p.total_pnl
            cum_pnl.append(running)
            times.append(p.close_timestamp)
        fig.add_trace(
            go.Scatter(x=times, y=cum_pnl, mode="lines", name="Cumulative PnL",
                       line=dict(color="#3498db", width=2)),
            row=2, col=2,
        )

    fig.update_layout(
        title_text=f"Trade Analysis — {run_name}",
        height=800,
        showlegend=False,
        template="plotly_dark",
    )

    path = str(output_dir / f"{run_name}_trades.html")
    fig.write_html(path)
    return path


def _dashboard_risk(
    portfolio: Portfolio,
    metrics: PerformanceMetrics,
    output_dir: Path,
    run_name: str,
) -> str:
    """Dashboard 3: Open positions over time, capital utilization, streaks."""
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            "Open Positions Over Time", "Capital Utilization %",
            "Win/Loss Streak Timeline", "Available vs Engaged Capital",
        ),
        vertical_spacing=0.12,
        horizontal_spacing=0.08,
    )

    if portfolio.equity_curve:
        timestamps = [s.timestamp for s in portfolio.equity_curve]

        # Open positions
        open_pos = [s.open_positions for s in portfolio.equity_curve]
        fig.add_trace(
            go.Scatter(x=timestamps, y=open_pos, mode="lines", name="Open Positions",
                       line=dict(color="#f39c12", width=1)),
            row=1, col=1,
        )

        # Capital utilization
        util = [
            (s.engaged_capital / s.total_capital * 100) if s.total_capital > 0 else 0
            for s in portfolio.equity_curve
        ]
        fig.add_trace(
            go.Scatter(x=timestamps, y=util, mode="lines", name="Utilization %",
                       line=dict(color="#e67e22", width=1),
                       fill="tozeroy", fillcolor="rgba(230,126,34,0.2)"),
            row=1, col=2,
        )

        # Available vs Engaged
        available = [s.available_capital for s in portfolio.equity_curve]
        engaged = [s.engaged_capital for s in portfolio.equity_curve]
        fig.add_trace(
            go.Scatter(x=timestamps, y=available, mode="lines", name="Available",
                       line=dict(color="#2ecc71", width=1)),
            row=2, col=2,
        )
        fig.add_trace(
            go.Scatter(x=timestamps, y=engaged, mode="lines", name="Engaged",
                       line=dict(color="#e74c3c", width=1)),
            row=2, col=2,
        )

    # Streak timeline
    sorted_pos = sorted(
        [p for p in portfolio.closed_positions if p.close_timestamp],
        key=lambda p: p.close_timestamp,
    )
    if sorted_pos:
        streak_vals = []
        streak_colors = []
        streak_times = []
        current_streak = 0
        for p in sorted_pos:
            if p.total_pnl > 0:
                current_streak = max(1, current_streak + 1) if current_streak > 0 else 1
            elif p.total_pnl < 0:
                current_streak = min(-1, current_streak - 1) if current_streak < 0 else -1
            else:
                current_streak = 0
            streak_vals.append(current_streak)
            streak_colors.append("#2ecc71" if current_streak > 0 else "#e74c3c" if current_streak < 0 else "#95a5a6")
            streak_times.append(p.close_timestamp)

        fig.add_trace(
            go.Bar(x=streak_times, y=streak_vals, name="Streak",
                   marker_color=streak_colors),
            row=2, col=1,
        )

    fig.update_layout(
        title_text=f"Risk Analysis — {run_name}",
        height=800,
        showlegend=True,
        template="plotly_dark",
    )

    path = str(output_dir / f"{run_name}_risk.html")
    fig.write_html(path)
    return path
