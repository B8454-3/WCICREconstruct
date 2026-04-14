"""Fit a small subset of SPM parameters for experiment5."""

from __future__ import annotations

import json
from dataclasses import asdict

from experiment5_spm_model.calibration import fit_identifiable_parameters
from experiment5_spm_model.config import DEFAULT_CONFIG, DEFAULT_SPM_PARAMETERS
from experiment5_spm_model.data_loader import (
    ExcelTimeSeriesLoader,
    OCVStepLoader,
    StepSummaryLoader,
    detect_hppc_protocol_window,
    detect_ocv_protocol_window,
    extract_battery_id,
    filter_step_summary_by_protocol,
)
from experiment5_spm_model.ocv_model import OCVModel
from experiment5_spm_model.preprocess import TimeSeriesPreprocessor


def main() -> None:
    """Run a lightweight SPM parameter fit."""
    battery_id = extract_battery_id(DEFAULT_CONFIG["input_file"])
    step_loader = StepSummaryLoader(
        sheet_keyword=DEFAULT_CONFIG["hppc_step_sheet_keyword"]
    )
    hppc_step_frame = step_loader.load(DEFAULT_CONFIG["input_file"], battery_id=battery_id)
    hppc_window = detect_hppc_protocol_window(
        hppc_step_frame,
        pulse_current_min_a=DEFAULT_CONFIG["hppc_pulse_current_min_a"],
        max_initial_prep_step_index=DEFAULT_CONFIG["hppc_max_initial_prep_step_index"],
    )

    loader = ExcelTimeSeriesLoader(
        file_path=DEFAULT_CONFIG["input_file"],
        sheet_name=DEFAULT_CONFIG["sheet_name"],
        use_columns=DEFAULT_CONFIG["raw_columns"],
    )
    preprocessor = TimeSeriesPreprocessor(
        time_column=DEFAULT_CONFIG["time_column"],
        current_column=DEFAULT_CONFIG["current_column"],
        voltage_column=DEFAULT_CONFIG["voltage_column"],
        charge_capacity_column=DEFAULT_CONFIG["charge_capacity_column"],
        discharge_capacity_column=DEFAULT_CONFIG["discharge_capacity_column"],
        time_step_floor_s=DEFAULT_CONFIG["time_step_floor_s"],
    )

    raw_frame = loader.transform(
        {
            "protocol_window": hppc_window,
            "use_columns": DEFAULT_CONFIG["raw_columns"],
        }
    )
    prepared_frame = preprocessor.transform(raw_frame)

    ocv_loader = OCVStepLoader(
        ocv_dir=DEFAULT_CONFIG["ocv_dir"],
        sheet_keyword=DEFAULT_CONFIG["ocv_sheet_keyword"],
    )
    ocv_step_frame = ocv_loader.load_for_battery(battery_id)
    ocv_window = detect_ocv_protocol_window(
        ocv_step_frame,
        min_cycle_count=DEFAULT_CONFIG["ocv_min_cycle_count"],
    )
    filtered_ocv_step_frame = filter_step_summary_by_protocol(ocv_step_frame, ocv_window)
    ocv_model = OCVModel.from_ocv_step_dataframe(
        filtered_ocv_step_frame,
        current_threshold_a=DEFAULT_CONFIG["ocv_current_threshold_a"],
        soc_min=DEFAULT_CONFIG["soc_min"],
        soc_max=DEFAULT_CONFIG["soc_max"],
    )

    fitted_parameters, rmse_v, report = fit_identifiable_parameters(
        data_frame=prepared_frame,
        base_parameters=DEFAULT_SPM_PARAMETERS,
        ocv_model=ocv_model,
    )
    print(
        json.dumps(
            {
                "hppc_protocol_window": hppc_window.to_metadata(),
                "ocv_protocol_window": ocv_window.to_metadata(),
                "fitted_parameters": report["fitted_parameters"],
                "fixed_parameters": report["fixed_parameters"],
                "identifiable_parameter_names": report["identifiable_parameter_names"],
                "all_parameters": asdict(fitted_parameters),
                "ocv_file": ocv_model.anchors.source_file,
                "ocv_sheet": ocv_model.anchors.source_sheet,
                "rmse_v": rmse_v,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
