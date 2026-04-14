"""Simulation helpers for the experiment5 SPM workflow."""

from __future__ import annotations

from dataclasses import asdict

import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from .ocv_model import OCVModel
from .spm_model import SPMParameters, SingleParticleModel


class SPMSimulator(BaseEstimator, TransformerMixin):
    """Run the SPM model over a preprocessed time series.

    Args:
        parameters: Model parameter set.
        ocv_model: Open-circuit-voltage model.
    """

    def __init__(self, parameters: SPMParameters, ocv_model: OCVModel):
        self.parameters = parameters
        self.ocv_model = ocv_model

    def fit(self, X=None, y=None):
        """Return the simulator unchanged.

        Args:
            X: Unused pipeline input.
            y: Unused target.

        Returns:
            SPMSimulator: The fitted instance.
        """
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Simulate voltage across an input time series.

        Args:
            X: Preprocessed time-series DataFrame.

        Returns:
            pd.DataFrame: Input frame augmented with simulation columns.
        """
        model = SingleParticleModel(self.parameters, self.ocv_model)
        state = model.initialize_state()
        result = X.copy()

        simulated_voltage = []
        simulated_soc = []
        simulated_ocv = []
        simulated_diffusion = []
        simulated_hysteresis = []

        for row in result.itertuples(index=False):
            state, voltage_v = model.step(
                state=state,
                current_a=float(row.current_a),
                dt_s=float(row.dt_s),
            )
            simulated_voltage.append(voltage_v)
            simulated_soc.append(state.soc)
            simulated_ocv.append(float(self.ocv_model.voltage(state.soc)))
            simulated_diffusion.append(state.diffusion_voltage_v)
            simulated_hysteresis.append(state.hysteresis_voltage_v)

        result["sim_voltage_v"] = simulated_voltage
        result["sim_soc"] = simulated_soc
        result["sim_ocv_v"] = simulated_ocv
        result["sim_diffusion_v"] = simulated_diffusion
        result["sim_hysteresis_v"] = simulated_hysteresis
        result["voltage_residual_v"] = result["voltage_v"] - result["sim_voltage_v"]
        return result

    def get_params_dict(self) -> dict:
        """Return the parameter dataclass as a dictionary.

        Returns:
            dict: Parameter mapping.
        """
        return asdict(self.parameters)
