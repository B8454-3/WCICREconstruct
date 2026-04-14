"""Configuration for the experiment5 SPM workflow."""

from pathlib import Path

from .spm_model import SPMParameters

EXPERIMENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EXPERIMENT_DIR.parent
DEFAULT_INPUT_FILE = PROJECT_ROOT / (
    "data/2 电芯特性试验/1 ACR&混合动力脉冲HPPC/2 混合动力脉冲HPPC/B001.xlsx"
)
DEFAULT_SHEET_NAME = "Channel-1_1"
DEFAULT_OUTPUT_DIR = EXPERIMENT_DIR / "outputs"
DEFAULT_OCV_DIR = PROJECT_ROOT / "data/2 电芯特性试验/4 OCV测试"

DEFAULT_CONFIG = {
    "input_file": str(DEFAULT_INPUT_FILE),
    "sheet_name": DEFAULT_SHEET_NAME,
    "current_column": "Current (A)",
    "voltage_column": "Voltage (V)",
    "time_column": "Date Time",
    "charge_capacity_column": "Charge Capacity (Ah)",
    "discharge_capacity_column": "Discharge Capacity (Ah)",
    "rest_current_threshold_a": 0.05,
    "soc_min": 0.01,
    "soc_max": 0.99,
    "time_step_floor_s": 1e-6,
    "output_dir": str(DEFAULT_OUTPUT_DIR),
    "ocv_dir": str(DEFAULT_OCV_DIR),
    "ocv_sheet_keyword": "StatisticsByStep",
    "ocv_current_threshold_a": 0.05,
    "raw_columns": [
        "Date Time",
        "Test Time (s)",
        "Step Time (s)",
        "Cycle Index",
        "Step Index",
        "Current (A)",
        "Voltage (V)",
        "Charge Capacity (Ah)",
        "Discharge Capacity (Ah)",
    ],
    "hppc_step_sheet_keyword": "StatisticsByStep",
    "hppc_pulse_current_min_a": 10.0,
    "hppc_max_initial_prep_step_index": 12,
    "ocv_min_cycle_count": 3,
}

DEFAULT_SPM_PARAMETERS = SPMParameters(
    nominal_capacity_ah=20.0,
    internal_resistance_ohm=0.0025,
    diffusion_resistance_ohm=0.0040,
    diffusion_time_constant_s=450.0,
    hysteresis_resistance_ohm=0.0015,
    hysteresis_time_constant_s=120.0,
    coulombic_efficiency=0.999,
    initial_soc=0.85,
)

FITTED_PARAMETER_NAMES = [
    "nominal_capacity_ah",
    "internal_resistance_ohm",
    "diffusion_resistance_ohm",
    "diffusion_time_constant_s",
    "initial_soc",
]

FIXED_PARAMETER_METADATA = {
    "hysteresis_resistance_ohm": {
        "value": DEFAULT_SPM_PARAMETERS.hysteresis_resistance_ohm,
        "status": "fixed_default",
        "reason": "Fast hysteresis term is only weakly identifiable from the current fitting workflow.",
    },
    "hysteresis_time_constant_s": {
        "value": DEFAULT_SPM_PARAMETERS.hysteresis_time_constant_s,
        "status": "fixed_default",
        "reason": "Fast hysteresis time constant is coupled with other dynamic terms and kept fixed in v2.",
    },
    "coulombic_efficiency": {
        "value": DEFAULT_SPM_PARAMETERS.coulombic_efficiency,
        "status": "literature_based",
        "reason": "Coulombic efficiency is near unity and not stably identifiable from this voltage-only objective.",
    },
}
