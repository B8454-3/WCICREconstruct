"""Single-particle-model-inspired voltage model for experiment5."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .ocv_model import OCVModel


@dataclass
class SPMParameters:
    """Configurable parameters for the engineering SPM model.

    Attributes:
        nominal_capacity_ah: Effective cell capacity.
        internal_resistance_ohm: Instantaneous ohmic resistance.
        diffusion_resistance_ohm: Dynamic polarization gain.
        diffusion_time_constant_s: Slow polarization time constant.
        hysteresis_resistance_ohm: Fast polarization gain.
        hysteresis_time_constant_s: Fast polarization time constant.
        coulombic_efficiency: Coulombic efficiency factor.
        initial_soc: Initial state of charge.
    """

    nominal_capacity_ah: float
    internal_resistance_ohm: float
    diffusion_resistance_ohm: float
    diffusion_time_constant_s: float
    hysteresis_resistance_ohm: float
    hysteresis_time_constant_s: float
    coulombic_efficiency: float
    initial_soc: float


@dataclass
class SPMState:
    """Dynamic model state.

    Attributes:
        soc: State of charge.
        diffusion_voltage_v: Slow diffusion-like polarization state.
        hysteresis_voltage_v: Fast polarization state.
    """

    soc: float
    diffusion_voltage_v: float = 0.0
    hysteresis_voltage_v: float = 0.0


class SingleParticleModel:
    """Simulate battery voltage with a minimal SPM-inspired state model."""

    def __init__(self, parameters: SPMParameters, ocv_model: OCVModel):
        self.parameters = parameters
        self.ocv_model = ocv_model

    def initialize_state(self, initial_soc: float | None = None) -> SPMState:
        """Create an initial simulation state.

        Args:
            initial_soc: Optional SOC override.

        Returns:
            SPMState: Initial state.
        """
        soc = self.parameters.initial_soc if initial_soc is None else initial_soc
        return SPMState(soc=float(np.clip(soc, 0.0, 1.0)))

    def step(self, state: SPMState, current_a: float, dt_s: float) -> tuple[SPMState, float]:
        """Advance the model one time step.

        Args:
            state: Previous model state.
            current_a: Applied current in amperes. Positive means discharge.
            dt_s: Time step in seconds.

        Returns:
            tuple[SPMState, float]: Updated state and terminal voltage.
        """
        dt_s = max(float(dt_s), 1e-6)
        params = self.parameters

        soc_delta = (
            current_a * dt_s / 3600.0 / max(params.nominal_capacity_ah, 1e-9)
        ) * params.coulombic_efficiency
        next_soc = float(np.clip(state.soc - soc_delta, 0.0, 1.0))

        diffusion_alpha = np.exp(-dt_s / max(params.diffusion_time_constant_s, 1e-6))
        hysteresis_alpha = np.exp(-dt_s / max(params.hysteresis_time_constant_s, 1e-6))

        next_diffusion_voltage = (
            diffusion_alpha * state.diffusion_voltage_v
            + (1.0 - diffusion_alpha) * params.diffusion_resistance_ohm * current_a
        )
        next_hysteresis_voltage = (
            hysteresis_alpha * state.hysteresis_voltage_v
            + (1.0 - hysteresis_alpha) * params.hysteresis_resistance_ohm * current_a
        )

        ocv_v = float(self.ocv_model.voltage(next_soc))
        terminal_voltage_v = (
            ocv_v
            - params.internal_resistance_ohm * current_a
            - next_diffusion_voltage
            - next_hysteresis_voltage
        )

        next_state = SPMState(
            soc=next_soc,
            diffusion_voltage_v=next_diffusion_voltage,
            hysteresis_voltage_v=next_hysteresis_voltage,
        )
        return next_state, terminal_voltage_v
