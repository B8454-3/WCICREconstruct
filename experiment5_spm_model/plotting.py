"""Plotting helpers for the experiment5 SPM workflow."""

from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd


def create_simulation_figure(data_frame: pd.DataFrame) -> go.Figure:
    """Create a measured-vs-simulated voltage figure.

    Args:
        data_frame: Simulation result DataFrame.

    Returns:
        go.Figure: Plotly figure with current, voltage, SOC, and residuals.
    """
    figure = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        subplot_titles=(
            "Current",
            "Measured vs Simulated Voltage",
            "Simulated SOC",
            "Voltage Residual",
        ),
    )

    time_s = data_frame["time_s"]
    figure.add_trace(
        go.Scatter(x=time_s, y=data_frame["current_a"], mode="lines", name="Current (A)"),
        row=1,
        col=1,
    )
    figure.add_trace(
        go.Scatter(x=time_s, y=data_frame["voltage_v"], mode="lines", name="Measured V"),
        row=2,
        col=1,
    )
    figure.add_trace(
        go.Scatter(
            x=time_s,
            y=data_frame["sim_voltage_v"],
            mode="lines",
            name="Simulated V",
        ),
        row=2,
        col=1,
    )
    figure.add_trace(
        go.Scatter(x=time_s, y=data_frame["sim_soc"], mode="lines", name="SOC"),
        row=3,
        col=1,
    )
    figure.add_trace(
        go.Scatter(
            x=time_s,
            y=data_frame["voltage_residual_v"],
            mode="lines",
            name="Residual V",
        ),
        row=4,
        col=1,
    )

    figure.update_layout(height=1100, template="plotly_white")
    figure.update_xaxes(title_text="Time (s)", row=4, col=1)
    figure.update_yaxes(title_text="A", row=1, col=1)
    figure.update_yaxes(title_text="V", row=2, col=1)
    figure.update_yaxes(title_text="SOC", row=3, col=1)
    figure.update_yaxes(title_text="V", row=4, col=1)
    return figure


def save_simulation_outputs(
    data_frame: pd.DataFrame,
    figure: go.Figure,
    output_dir: str,
    stem: str,
) -> tuple[Path, Path]:
    """Save simulation tabular and figure outputs.

    Args:
        data_frame: Simulation result DataFrame.
        figure: Plotly figure to save.
        output_dir: Output directory path.
        stem: Shared output filename stem.

    Returns:
        tuple[Path, Path]: CSV path and HTML path.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    csv_path = output_path / f"{stem}.csv"
    html_path = output_path / f"{stem}.html"
    data_frame.to_csv(csv_path, index=False)
    figure.write_html(html_path, include_plotlyjs="cdn")
    return csv_path, html_path
