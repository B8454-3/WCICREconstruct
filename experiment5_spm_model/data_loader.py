"""Data loading utilities for the experiment5 SPM workflow."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable

import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


@dataclass(frozen=True)
class ProtocolWindow:
    """Describe a selected protocol window.

    Attributes:
        cycle_index_min: Lower inclusive cycle index.
        step_index_min: Lower inclusive step index.
        selected_cycles: Cycle indices retained for the protocol.
        selected_step_indices: Step indices retained for the protocol.
        source_file: Workbook path used to infer the window.
        source_sheet: Step-summary sheet used to infer the window.
        strategy: Human-readable selection strategy.
    """

    cycle_index_min: int
    step_index_min: int
    selected_cycles: tuple[int, ...]
    selected_step_indices: tuple[int, ...]
    source_file: str
    source_sheet: str
    strategy: str

    def to_metadata(self) -> dict:
        """Return a JSON-serializable metadata mapping."""
        return {
            "cycle_index_min": self.cycle_index_min,
            "step_index_min": self.step_index_min,
            "selected_cycles": list(self.selected_cycles),
            "selected_step_indices": list(self.selected_step_indices),
            "source_file": self.source_file,
            "source_sheet": self.source_sheet,
            "strategy": self.strategy,
        }


class ExcelTimeSeriesLoader(BaseEstimator, TransformerMixin):
    """Load a battery time-series sheet from an Excel workbook.

    Args:
        file_path: Path to the Excel workbook.
        sheet_name: Sheet name to load.
        use_columns: Optional column subset to read from the raw sheet.

    Raises:
        FileNotFoundError: If the workbook does not exist.
        ValueError: If the requested sheet is missing.
    """

    def __init__(
        self,
        file_path: str,
        sheet_name: str,
        use_columns: Iterable[str] | None = None,
    ):
        self.file_path = Path(file_path)
        self.sheet_name = sheet_name
        self.use_columns = list(use_columns) if use_columns is not None else None

    def fit(self, X=None, y=None):
        """Return the loader unchanged.

        Args:
            X: Unused pipeline input.
            y: Unused target.

        Returns:
            ExcelTimeSeriesLoader: The fitted instance.
        """
        return self

    def transform(self, X=None) -> pd.DataFrame:
        """Read the configured workbook sheet into a DataFrame.

        Args:
            X: Optional override dictionary with `file_path`, `sheet_name`,
                `use_columns`, and `protocol_window`.

        Returns:
            pd.DataFrame: Loaded sheet data.

        Raises:
            FileNotFoundError: If the workbook does not exist.
            ValueError: If the sheet cannot be found.
        """
        file_path = self.file_path
        sheet_name = self.sheet_name
        use_columns = self.use_columns
        protocol_window = None

        if isinstance(X, dict):
            file_path = Path(X.get("file_path", file_path))
            sheet_name = X.get("sheet_name", sheet_name)
            use_columns = X.get("use_columns", use_columns)
            protocol_window = X.get("protocol_window")

        if not file_path.exists():
            raise FileNotFoundError(f"Workbook not found: {file_path}")

        workbook = pd.ExcelFile(file_path)
        if sheet_name not in workbook.sheet_names:
            raise ValueError(
                f"Sheet '{sheet_name}' not found in {file_path}. "
                f"Available sheets: {workbook.sheet_names}"
            )

        data_frame = pd.read_excel(file_path, sheet_name=sheet_name, usecols=use_columns)
        data_frame.columns = [str(column).strip() for column in data_frame.columns]
        if protocol_window is not None:
            data_frame = filter_time_series_by_protocol(data_frame, protocol_window)

        data_frame = data_frame.reset_index(drop=True)
        data_frame["source_file"] = str(file_path)
        data_frame["source_sheet"] = sheet_name
        return data_frame


class OCVStepLoader:
    """Load step-summary data from a dedicated OCV workbook.

    Args:
        ocv_dir: Directory containing OCV workbooks.
        sheet_keyword: Keyword used to identify the step-summary sheet.
    """

    def __init__(self, ocv_dir: str, sheet_keyword: str = "StatisticsByStep"):
        self.ocv_dir = Path(ocv_dir)
        self.sheet_keyword = sheet_keyword

    def load_for_battery(self, battery_id: str) -> pd.DataFrame:
        """Load the OCV step summary for a battery.

        Args:
            battery_id: Battery identifier such as `B001`.

        Returns:
            pd.DataFrame: OCV step-summary DataFrame.

        Raises:
            FileNotFoundError: If the OCV workbook does not exist.
            ValueError: If a matching step-summary sheet is not found.
        """
        workbook_path = self.ocv_dir / f"{battery_id}.xlsx"
        return load_step_summary(workbook_path, self.sheet_keyword, battery_id=battery_id)


class StepSummaryLoader:
    """Load normalized step-summary sheets for a workbook."""

    def __init__(self, sheet_keyword: str = "StatisticsByStep"):
        self.sheet_keyword = sheet_keyword

    def load(self, file_path: str, battery_id: str | None = None) -> pd.DataFrame:
        """Load a normalized step-summary frame for a workbook."""
        return load_step_summary(Path(file_path), self.sheet_keyword, battery_id=battery_id)


def load_step_summary(
    workbook_path: Path,
    sheet_keyword: str,
    battery_id: str | None = None,
) -> pd.DataFrame:
    """Load and normalize a workbook step-summary sheet.

    Args:
        workbook_path: Workbook path.
        sheet_keyword: Keyword used to identify the step-summary sheet.
        battery_id: Optional battery identifier to append.

    Returns:
        pd.DataFrame: Normalized step-summary DataFrame.

    Raises:
        FileNotFoundError: If the workbook does not exist.
        ValueError: If a matching step-summary sheet is not found.
    """
    if not workbook_path.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook_path}")

    workbook = pd.ExcelFile(workbook_path)
    matching_sheets = [
        sheet_name for sheet_name in workbook.sheet_names if sheet_keyword in sheet_name
    ]
    if not matching_sheets:
        raise ValueError(
            f"No step-summary sheet containing '{sheet_keyword}' was found in {workbook_path}."
        )

    data_frame = pd.read_excel(workbook_path, sheet_name=matching_sheets[0])
    data_frame.columns = [str(column).strip() for column in data_frame.columns]
    data_frame["source_file"] = str(workbook_path)
    data_frame["source_sheet"] = matching_sheets[0]
    if battery_id is not None:
        data_frame["battery_id"] = battery_id
    return data_frame


def detect_hppc_protocol_window(
    step_summary_frame: pd.DataFrame,
    pulse_current_min_a: float,
    max_initial_prep_step_index: int,
) -> ProtocolWindow:
    """Infer the HPPC protocol window from a step-summary frame.

    Args:
        step_summary_frame: HPPC step-summary DataFrame.
        pulse_current_min_a: Minimum absolute current treated as a pulse.
        max_initial_prep_step_index: Largest step index still considered prep.

    Returns:
        ProtocolWindow: Selected HPPC window metadata.

    Raises:
        ValueError: If the pulse-test region cannot be inferred.
    """
    required_columns = ["Cycle Index", "Step Index", "Current (A)"]
    _validate_required_columns(step_summary_frame, required_columns)

    frame = step_summary_frame.copy()
    frame["Cycle Index"] = pd.to_numeric(frame["Cycle Index"], errors="coerce")
    frame["Step Index"] = pd.to_numeric(frame["Step Index"], errors="coerce")
    frame["Current (A)"] = pd.to_numeric(frame["Current (A)"], errors="coerce")
    frame = frame.dropna(subset=required_columns)

    pulse_frame = frame.loc[
        (frame["Current (A)"].abs() >= pulse_current_min_a)
        & (frame["Step Index"] > max_initial_prep_step_index)
    ].copy()
    if pulse_frame.empty:
        raise ValueError("Could not infer the HPPC pulse window from the step summary.")

    cycle_index_min = int(pulse_frame["Cycle Index"].min())
    step_index_min = int(pulse_frame["Step Index"].min())
    selected_cycles = tuple(sorted({int(value) for value in frame["Cycle Index"]}))
    selected_steps = tuple(
        sorted(
            {
                int(value)
                for value in frame.loc[
                    (frame["Cycle Index"] >= cycle_index_min)
                    & (frame["Step Index"] >= step_index_min),
                    "Step Index",
                ]
            }
        )
    )
    if not selected_steps:
        raise ValueError("Detected an empty HPPC step selection.")

    return ProtocolWindow(
        cycle_index_min=cycle_index_min,
        step_index_min=step_index_min,
        selected_cycles=selected_cycles,
        selected_step_indices=selected_steps,
        source_file=str(frame["source_file"].iloc[0]) if "source_file" in frame else "",
        source_sheet=str(frame["source_sheet"].iloc[0]) if "source_sheet" in frame else "",
        strategy="first high-current pulse after prep block",
    )


def detect_ocv_protocol_window(
    step_summary_frame: pd.DataFrame,
    min_cycle_count: int,
) -> ProtocolWindow:
    """Infer the repeated OCV protocol window from a step-summary frame.

    Args:
        step_summary_frame: OCV step-summary DataFrame.
        min_cycle_count: Minimum repeated cycle count expected for the OCV protocol.

    Returns:
        ProtocolWindow: Selected OCV window metadata.

    Raises:
        ValueError: If the repeated OCV protocol cannot be inferred.
    """
    required_columns = ["Cycle Index", "Step Index"]
    _validate_required_columns(step_summary_frame, required_columns)

    frame = step_summary_frame.copy()
    frame["Cycle Index"] = pd.to_numeric(frame["Cycle Index"], errors="coerce")
    frame["Step Index"] = pd.to_numeric(frame["Step Index"], errors="coerce")
    frame = frame.dropna(subset=required_columns)

    counts = frame.groupby("Step Index")["Cycle Index"].nunique().sort_values(ascending=False)
    repeated_steps = counts.loc[counts >= min_cycle_count].index.tolist()
    if not repeated_steps:
        raise ValueError("Could not infer the repeated OCV protocol window.")

    step_index_min = int(min(repeated_steps))
    selected_cycles = tuple(
        sorted(
            {
                int(value)
                for value in frame.loc[frame["Step Index"] >= step_index_min, "Cycle Index"]
            }
        )
    )
    if not selected_cycles:
        raise ValueError("Detected an empty OCV cycle selection.")

    return ProtocolWindow(
        cycle_index_min=int(min(selected_cycles)),
        step_index_min=step_index_min,
        selected_cycles=selected_cycles,
        selected_step_indices=tuple(sorted(int(value) for value in repeated_steps)),
        source_file=str(frame["source_file"].iloc[0]) if "source_file" in frame else "",
        source_sheet=str(frame["source_sheet"].iloc[0]) if "source_sheet" in frame else "",
        strategy="repeated cycle template after prep block",
    )


def filter_time_series_by_protocol(
    data_frame: pd.DataFrame,
    protocol_window: ProtocolWindow,
) -> pd.DataFrame:
    """Filter raw time-series rows to a selected protocol window."""
    required_columns = ["Cycle Index", "Step Index"]
    _validate_required_columns(data_frame, required_columns)

    frame = data_frame.copy()
    frame["Cycle Index"] = pd.to_numeric(frame["Cycle Index"], errors="coerce")
    frame["Step Index"] = pd.to_numeric(frame["Step Index"], errors="coerce")
    frame = frame.dropna(subset=required_columns)

    cycle_mask = frame["Cycle Index"].isin(protocol_window.selected_cycles)
    step_mask = frame["Step Index"] >= protocol_window.step_index_min
    filtered = frame.loc[cycle_mask & step_mask].copy()
    if filtered.empty:
        raise ValueError("Protocol window filtering removed all raw time-series rows.")

    return filtered


def filter_step_summary_by_protocol(
    data_frame: pd.DataFrame,
    protocol_window: ProtocolWindow,
) -> pd.DataFrame:
    """Filter a step-summary frame to a selected protocol window."""
    required_columns = ["Cycle Index", "Step Index"]
    _validate_required_columns(data_frame, required_columns)

    frame = data_frame.copy()
    frame["Cycle Index"] = pd.to_numeric(frame["Cycle Index"], errors="coerce")
    frame["Step Index"] = pd.to_numeric(frame["Step Index"], errors="coerce")
    frame = frame.dropna(subset=required_columns)

    cycle_mask = frame["Cycle Index"].isin(protocol_window.selected_cycles)
    step_mask = frame["Step Index"].isin(protocol_window.selected_step_indices)
    filtered = frame.loc[cycle_mask & step_mask].copy()
    if filtered.empty:
        raise ValueError("Protocol window filtering removed all step-summary rows.")

    return filtered


def extract_battery_id(file_path: str) -> str:
    """Extract the battery identifier from a workbook path.

    Args:
        file_path: Source workbook path.

    Returns:
        str: Battery identifier such as `B001`.

    Raises:
        ValueError: If the battery identifier cannot be parsed.
    """
    match = re.search(r"(B\d{3})", Path(file_path).name.upper())
    if not match:
        raise ValueError(f"Could not extract battery ID from path: {file_path}")

    return match.group(1)


class DeltaFrameSelector(BaseEstimator, TransformerMixin):
    """Normalize a DataFrame loaded from an upstream Delta workflow.

    Args:
        copy_frame: Whether to return a copy of the input DataFrame.
    """

    def __init__(self, copy_frame: bool = True):
        self.copy_frame = copy_frame

    def fit(self, X=None, y=None):
        """Return the selector unchanged.

        Args:
            X: Unused pipeline input.
            y: Unused target.

        Returns:
            DeltaFrameSelector: The fitted instance.
        """
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Validate and return a normalized DataFrame.

        Args:
            X: Input DataFrame.

        Returns:
            pd.DataFrame: Normalized DataFrame.

        Raises:
            TypeError: If `X` is not a DataFrame.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError("DeltaFrameSelector expects a pandas DataFrame input.")

        return X.copy() if self.copy_frame else X


def _validate_required_columns(data_frame: pd.DataFrame, columns: list[str]) -> None:
    """Validate that required columns exist in a DataFrame."""
    missing_columns = [column for column in columns if column not in data_frame.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")
