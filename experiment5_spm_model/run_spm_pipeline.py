"""Run the experiment5 SPM simulation pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from sklearn.pipeline import Pipeline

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
from experiment5_spm_model.plotting import (
    create_simulation_figure,
    save_simulation_outputs,
)
from experiment5_spm_model.preprocess import TimeSeriesPreprocessor
from experiment5_spm_model.simulator import SPMSimulator


def build_pipeline(ocv_model: OCVModel, hppc_window) -> Pipeline:
    """Build the experiment5 simulation pipeline.

    Args:
        ocv_model: Open-circuit-voltage model.
        hppc_window: Selected HPPC protocol window metadata.

    Returns:
        Pipeline: Configured sklearn pipeline.
    """
    return Pipeline(
        steps=[
            (
                "loader",
                ExcelTimeSeriesLoader(
                    file_path=DEFAULT_CONFIG["input_file"],
                    sheet_name=DEFAULT_CONFIG["sheet_name"],
                    use_columns=DEFAULT_CONFIG["raw_columns"],
                ),
            ),
            (
                "preprocess",
                TimeSeriesPreprocessor(
                    time_column=DEFAULT_CONFIG["time_column"],
                    current_column=DEFAULT_CONFIG["current_column"],
                    voltage_column=DEFAULT_CONFIG["voltage_column"],
                    charge_capacity_column=DEFAULT_CONFIG["charge_capacity_column"],
                    discharge_capacity_column=DEFAULT_CONFIG[
                        "discharge_capacity_column"
                    ],
                    time_step_floor_s=DEFAULT_CONFIG["time_step_floor_s"],
                ),
            ),
            ("simulate", SPMSimulator(DEFAULT_SPM_PARAMETERS, ocv_model)),
        ]
    )


def main() -> None:
    """Execute the SPM simulation pipeline and save outputs."""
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

    pipeline = build_pipeline(ocv_model, hppc_window)
    result_frame = pipeline.fit_transform(
        X={
            "protocol_window": hppc_window,
            "use_columns": DEFAULT_CONFIG["raw_columns"],
        }
    )
    figure = create_simulation_figure(result_frame)

    source_stem = Path(DEFAULT_CONFIG["input_file"]).stem
    csv_path, html_path = save_simulation_outputs(
        data_frame=result_frame,
        figure=figure,
        output_dir=DEFAULT_CONFIG["output_dir"],
        stem=f"spm_simulation_{source_stem}",
    )

    summary = {
        "input_file": DEFAULT_CONFIG["input_file"],
        "sheet_name": DEFAULT_CONFIG["sheet_name"],
        "hppc_protocol_window": hppc_window.to_metadata(),
        "ocv_protocol_window": ocv_window.to_metadata(),
        "ocv_file": ocv_model.anchors.source_file,
        "ocv_sheet": ocv_model.anchors.source_sheet,
        "num_rows": int(len(result_frame)),
        "csv_path": str(csv_path),
        "html_path": str(html_path),
        "mean_abs_residual_v": float(result_frame["voltage_residual_v"].abs().mean()),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
