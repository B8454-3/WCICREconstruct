"""OCV model utilities for experiment5 SPM workflows."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class OCVAnchorSet:
    """Container for OCV anchor points.

    Attributes:
        soc: Monotonic SOC support points.
        ocv_v: OCV values aligned to `soc`.
        source_file: Workbook path used to generate anchors.
        source_sheet: Worksheet used to generate anchors.
    """

    soc: np.ndarray
    ocv_v: np.ndarray
    source_file: str = ""
    source_sheet: str = ""


class OCVModel:
    """Interpolate open-circuit voltage as a function of SOC."""

    def __init__(self, anchors: OCVAnchorSet):
        self.anchors = self._validate_anchors(anchors)

    @classmethod
    def from_ocv_step_dataframe(
        cls,
        data_frame: pd.DataFrame,
        current_threshold_a: float,
        soc_min: float,
        soc_max: float,
    ) -> "OCVModel":
        """Build an OCV model from a dedicated OCV step-summary sheet.

        Args:
            data_frame: OCV step-summary DataFrame.
            current_threshold_a: Absolute current threshold used to identify rest steps.
            soc_min: Lower SOC clamp.
            soc_max: Upper SOC clamp.

        Returns:
            OCVModel: Interpolated OCV model.

        Raises:
            ValueError: If valid OCV anchors cannot be extracted.
        """
        required_columns = [
            "Current (A)",
            "Voltage (V)",
            "Charge Capacity (Ah)",
            "Discharge Capacity (Ah)",
        ]
        missing_columns = [
            column for column in required_columns if column not in data_frame.columns
        ]
        if missing_columns:
            raise ValueError(f"Missing OCV step-summary columns: {missing_columns}")

        frame = data_frame.copy()
        for column in required_columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")

        frame = frame.dropna(subset=["Voltage (V)"])
        rest_frame = frame.loc[frame["Current (A)"].abs() <= current_threshold_a].copy()
        if rest_frame.empty:
            raise ValueError("No near-rest OCV steps were found in the OCV workbook.")

        net_capacity = (
            rest_frame["Charge Capacity (Ah)"] - rest_frame["Discharge Capacity (Ah)"]
        )
        net_capacity = net_capacity - float(net_capacity.min())
        span = float(net_capacity.max() - net_capacity.min())
        if span <= 0:
            raise ValueError("OCV step summary does not contain a usable capacity span.")

        soc = soc_max - (net_capacity / span) * (soc_max - soc_min)
        anchors = OCVAnchorSet(
            soc=np.asarray(np.clip(soc, soc_min, soc_max), dtype=float),
            ocv_v=rest_frame["Voltage (V)"].to_numpy(dtype=float),
            source_file=(
                str(rest_frame["source_file"].iloc[0]) if "source_file" in rest_frame else ""
            ),
            source_sheet=(
                str(rest_frame["source_sheet"].iloc[0]) if "source_sheet" in rest_frame else ""
            ),
        )
        return cls(anchors=anchors)

    def voltage(self, soc: np.ndarray | float) -> np.ndarray:
        """Evaluate OCV at one or more SOC values.

        Args:
            soc: Scalar or array-like SOC values.

        Returns:
            np.ndarray: Interpolated OCV values.
        """
        soc_array = np.asarray(soc, dtype=float)
        clipped_soc = np.clip(soc_array, self.anchors.soc[0], self.anchors.soc[-1])
        return np.interp(clipped_soc, self.anchors.soc, self.anchors.ocv_v)

    @staticmethod
    def _validate_anchors(anchors: OCVAnchorSet) -> OCVAnchorSet:
        """Validate and sort OCV anchors.

        Args:
            anchors: Candidate anchor set.

        Returns:
            OCVAnchorSet: Validated anchor set.

        Raises:
            ValueError: If fewer than two unique anchors remain.
        """
        frame = pd.DataFrame({"soc": anchors.soc, "ocv_v": anchors.ocv_v})
        frame = frame.dropna().sort_values("soc")
        frame = frame.drop_duplicates(subset=["soc"])
        if len(frame) < 2:
            raise ValueError("At least two valid OCV anchors are required.")

        return OCVAnchorSet(
            soc=frame["soc"].to_numpy(dtype=float),
            ocv_v=frame["ocv_v"].to_numpy(dtype=float),
            source_file=anchors.source_file,
            source_sheet=anchors.source_sheet,
        )
