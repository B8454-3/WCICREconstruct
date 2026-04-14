"""Preprocessing utilities for experiment5 SPM inputs."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class TimeSeriesPreprocessor(BaseEstimator, TransformerMixin):
    """Normalize raw battery time-series data for simulation.

    Args:
        time_column: Timestamp column name.
        current_column: Current column name.
        voltage_column: Voltage column name.
        charge_capacity_column: Charge capacity column name.
        discharge_capacity_column: Discharge capacity column name.
        current_positive_for_discharge: Whether positive current represents
            discharge after preprocessing.
        time_step_floor_s: Minimum allowed time step in seconds.

    Raises:
        ValueError: If required columns are missing or time is invalid.
    """

    def __init__(
        self,
        time_column: str,
        current_column: str,
        voltage_column: str,
        charge_capacity_column: str,
        discharge_capacity_column: str,
        current_positive_for_discharge: bool = True,
        time_step_floor_s: float = 1e-6,
    ):
        self.time_column = time_column
        self.current_column = current_column
        self.voltage_column = voltage_column
        self.charge_capacity_column = charge_capacity_column
        self.discharge_capacity_column = discharge_capacity_column
        self.current_positive_for_discharge = current_positive_for_discharge
        self.time_step_floor_s = time_step_floor_s

    def fit(self, X=None, y=None):
        """Return the preprocessor unchanged.

        Args:
            X: Unused pipeline input.
            y: Unused target.

        Returns:
            TimeSeriesPreprocessor: The fitted instance.
        """
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Create a model-ready time-series DataFrame.

        Args:
            X: Raw input DataFrame.

        Returns:
            pd.DataFrame: Preprocessed DataFrame.

        Raises:
            ValueError: If required columns are missing or timestamps fail parsing.
        """
        required_columns = [
            self.time_column,
            self.current_column,
            self.voltage_column,
        ]
        missing_columns = [
            column for column in required_columns if column not in X.columns
        ]
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")

        data_frame = X.copy()
        data_frame[self.time_column] = pd.to_datetime(
            data_frame[self.time_column], errors="coerce"
        )
        data_frame = data_frame.dropna(subset=[self.time_column])
        data_frame = data_frame.sort_values(self.time_column)
        data_frame = data_frame.drop_duplicates(subset=[self.time_column])
        data_frame = data_frame.reset_index(drop=True)

        if data_frame.empty:
            raise ValueError("No valid rows remained after timestamp parsing.")

        data_frame["time_s"] = (
            data_frame[self.time_column] - data_frame[self.time_column].iloc[0]
        ).dt.total_seconds()

        dt_s = data_frame["time_s"].diff().fillna(0.0)
        if (dt_s.iloc[1:] < 0).any():
            raise ValueError("Timestamps must be monotonic after preprocessing.")

        data_frame["dt_s"] = np.maximum(dt_s.to_numpy(dtype=float), self.time_step_floor_s)
        data_frame.loc[data_frame.index[0], "dt_s"] = self.time_step_floor_s

        data_frame["current_a"] = pd.to_numeric(
            data_frame[self.current_column], errors="coerce"
        )
        data_frame["voltage_v"] = pd.to_numeric(
            data_frame[self.voltage_column], errors="coerce"
        )
        data_frame = data_frame.dropna(subset=["current_a", "voltage_v"])
        data_frame = data_frame.reset_index(drop=True)

        if not self.current_positive_for_discharge:
            data_frame["current_a"] = -data_frame["current_a"]

        self._append_capacity_columns(data_frame)
        data_frame["sample_index"] = np.arange(len(data_frame), dtype=int)
        return data_frame

    def _append_capacity_columns(self, data_frame: pd.DataFrame) -> None:
        """Append normalized capacity helper columns in-place.

        Args:
            data_frame: Preprocessed DataFrame.
        """
        charge = self._coerce_optional_column(data_frame, self.charge_capacity_column)
        discharge = self._coerce_optional_column(
            data_frame, self.discharge_capacity_column
        )

        data_frame["charge_capacity_ah"] = charge
        data_frame["discharge_capacity_ah"] = discharge
        data_frame["net_capacity_ah"] = charge - discharge

    @staticmethod
    def _coerce_optional_column(
        data_frame: pd.DataFrame,
        column_name: str,
    ) -> pd.Series:
        """Coerce an optional numeric column or return zeros.

        Args:
            data_frame: Source DataFrame.
            column_name: Optional column name.

        Returns:
            pd.Series: Numeric series aligned to the DataFrame index.
        """
        if column_name not in data_frame.columns:
            return pd.Series(0.0, index=data_frame.index, dtype=float)

        series = pd.to_numeric(data_frame[column_name], errors="coerce")
        return series.ffill().fillna(0.0)
