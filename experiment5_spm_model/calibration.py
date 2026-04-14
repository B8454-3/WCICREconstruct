"""Calibration helpers for the experiment5 SPM workflow."""

from __future__ import annotations

from dataclasses import replace
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

from .config import FITTED_PARAMETER_NAMES, FIXED_PARAMETER_METADATA
from .ocv_model import OCVModel
from .simulator import SPMSimulator
from .spm_model import SPMParameters

try:
    from scipy.optimize import minimize
except ImportError:  # pragma: no cover - optional dependency
    minimize = None


def voltage_rmse(data_frame: pd.DataFrame) -> float:
    """Compute RMSE between measured and simulated voltage.

    Args:
        data_frame: Simulation result DataFrame.

    Returns:
        float: Root-mean-squared voltage error.
    """
    residual = data_frame["voltage_residual_v"].to_numpy(dtype=float)
    return float(np.sqrt(np.mean(np.square(residual))))


def fit_identifiable_parameters(
    data_frame: pd.DataFrame,
    base_parameters: SPMParameters,
    ocv_model: OCVModel,
    parameter_names: Sequence[str] | None = None,
) -> tuple[SPMParameters, float, dict]:
    """Fit only the identifiable subset of SPM parameters.

    Args:
        data_frame: Preprocessed input data.
        base_parameters: Starting parameter set.
        ocv_model: OCV model used for simulation.
        parameter_names: Optional override list of identifiable parameter names.

    Returns:
        tuple[SPMParameters, float, dict]: Best-fit parameters, final RMSE,
        and a report containing fitted and fixed parameter metadata.

    Raises:
        ImportError: If SciPy is unavailable.
        ValueError: If any requested parameter name is invalid.
    """
    if minimize is None:
        raise ImportError("scipy is required for parameter fitting.")

    names = list(parameter_names or FITTED_PARAMETER_NAMES)
    for name in names:
        if not hasattr(base_parameters, name):
            raise ValueError(f"Unknown SPM parameter: {name}")
        if name in FIXED_PARAMETER_METADATA:
            raise ValueError(f"Parameter '{name}' is marked fixed and cannot be fitted.")

    x0 = np.asarray([getattr(base_parameters, name) for name in names], dtype=float)

    def objective(values: np.ndarray) -> float:
        candidate = base_parameters
        for name, value in zip(names, values):
            candidate = replace(candidate, **{name: float(value)})

        simulator = SPMSimulator(candidate, ocv_model)
        simulated = simulator.fit_transform(data_frame)
        return voltage_rmse(simulated)

    bounds = [
        (1.0, 100.0) if name == "nominal_capacity_ah" else
        (0.0, 0.05) if name.endswith("resistance_ohm") else
        (1.0, 5000.0) if name.endswith("time_constant_s") else
        (0.0, 1.0)
        for name in names
    ]

    result = minimize(objective, x0=x0, bounds=bounds, method="L-BFGS-B")
    fitted = base_parameters
    fitted_values = {}
    for name, value in zip(names, result.x):
        fitted = replace(fitted, **{name: float(value)})
        fitted_values[name] = float(value)

    report = {
        "fitted_parameters": fitted_values,
        "fixed_parameters": FIXED_PARAMETER_METADATA,
        "identifiable_parameter_names": names,
    }
    return fitted, float(result.fun), report
