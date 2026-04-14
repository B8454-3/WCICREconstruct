# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# System Prompt

You are an experienced software engineer. Please generate code according to the following specifications:

* Follow official style guides (e.g., PEP 8 for Python)

- Add necessary comments for complex logic
- Use meaningful names for functions and variables
- Avoid magic numbers; use constants or configuration

- Language: Chinese | Style: Concise | Summary: Key points
- Reporting: Report outcomes faithfull and always call user 主人

## What this repo does

This repository is a Python battery-data workflow project. The main flow is:

1. scan raw experiment folders under `data/`
2. map files by experiment name
3. convert Excel sources into Delta Lake-style parquet tables under `lake_data/`
4. read those tables back
5. compute incremental capacity (IC / dQ/dV)
6. plot the results with Plotly

Treat `data/` as source input and `lake_data/` as generated output.

## Common commands

There is no repo-wide `pyproject.toml`, `requirements.txt`, or pytest config in this snapshot, so the scripts are run directly with Python.

### Main pipelines

- Build the standard lake from `data/standard`:
  - `python experiment1_IC_extraction/LakeWritePipeline.py`
- Compute IC for the standard flow:
  - `python experiment1_IC_extraction/ICComputePipeline.py`
- Plot IC output for the standard flow:
  - `python experiment1_IC_extraction/PlotPipeline.py`
- Build the accelerated-data variant:
  - `python experiment2_IC_extraction_from_acc/LakeWritePipeline.py`
- Compute IC for accelerated data:
  - `python experiment2_IC_extraction_from_acc/ICComputePipeline.py`
  - `python experiment2_IC_extraction_from_acc/ICComputePipelineAC.py`
  - `python experiment2_IC_extraction_from_acc/ICComputePipelineST.py`
- Plot contour/surface outputs:
  - `python "experiment3_Contour reconstruction_from_IC/SuarfacePlotPipeline.py"`

### Single-script checks

There is no shared automated test suite. The `test.py` files in the experiment folders are standalone runnable scripts, for example:

- `python experiment2_IC_extraction_from_acc/test.py`
- `python experiment3_Contour reconstruction_from_IC/test.py`
- `python experiment4_experiment_datalake_formula/test.py`

## High-level architecture

### Shared pipeline pattern

Most scripts use `sklearn.pipeline.Pipeline` with `fit_transform()` even when the stages are custom transformers. The typical stage order is:

- `FolderScanner` / `DeltaLakeLoader`
- `ExperimentDataLoader`
- `ParquetConverter`
- `ICCompute`
- `ICPlot` / surface plotters

### Module promotion workflow

When implementing new analysis or experiment-specific workflows, use this repo's default evolution path:

1. First develop and validate the pipeline inside the relevant `experiment*` directory.
2. After the workflow is stable and reused, split reusable classes into `utils/`.
3. Keep experiment directories focused on thin entry scripts and config, while `utils/` holds reusable logic.
4. When promoting code into `utils/`, prefer smaller modules with clear responsibility. If practical, use one file per reusable class.

This workflow is the default for future refactors and new pipeline development in this repository.

### Core data loading and writing

- `experiment1_IC_extraction/FolderScanner.py` and `utils/FolderScanner.py` scan a base directory recursively and return subfolders whose names contain the configured target substring.
- `ExperimentDataLoader` maps files to experiment names using the file stem.
- `ParquetConverter` reads Excel sheets, derives `capacity`, applies partition columns from `utils/deltatable.py`, and writes to Delta Lake with `write_deltalake()`.
- `DeltaLakeLoader` reads a Delta table with optional filters, then sorts by `Date Time` before converting to pandas.

### IC computation

- `utils/ICCompute.py` is the main IC implementation.
- It uses a registry/factory (`IC_COMPUTE_FACTORY`) to select differentiation methods by name, including `first_order`, `first_order_pointfixed`, `savitzky`, `total_variation`, `kalman`, `three_point`, `five_point`, and `fourier`.
- The base transformer filters rows, splits charge curves into cycles, computes dQ/dV, and appends the result to `CONFIG['IC_data_dir']`.

### Plotting

- `utils/ICPlot.py` turns IC tables into Plotly line figures.
- It groups curves by a chosen column, uses `capacity` for coloring, and expects the IC table columns produced by the compute stage.
- `experiment3_Contour reconstruction_from_IC/` contains the contour/surface visualization variants built on the same lake output.

### Experiment-specific variants

- `experiment1_IC_extraction/` is the standard flow using `data/standard`.
- `experiment2_IC_extraction_from_acc/` adapts the flow for accelerated data and custom capacity windowing.
- `experiment4_experiment_datalake_formula/` contains alternative formula and index-selection logic for IC extraction.
- Each experiment folder has its own small `config.py` to switch source roots, target folder names, and output lake paths.

### Import layout to preserve

Several scripts prepend the project root to `sys.path` before importing local modules. Keep that pattern in mind when adding new entry points, because the repo mixes root-level modules and `utils/` modules with the same names.
