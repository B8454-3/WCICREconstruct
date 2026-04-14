from sklearn.base import BaseEstimator, TransformerMixin
from pathlib import Path
import pandas as pd
from deltalake import write_deltalake
from utils.deltatable import extract_partitions
class ParquetConverter(BaseEstimator, TransformerMixin):
    """Convert experiment files to parquet and store into a partitioned
    delta-lake style folder under CONFIG['lake_dir'].

    Expects input as the `files_by_experiment` mapping produced by
    `ExperimentDataLoader.transform()`.
    """
    def __init__(self, lake_dir: str = None, partition_expr: str = None):
        self.lake_dir = Path(lake_dir) if lake_dir is not None else Path(CONFIG['lake_dir'])
        self.partition_expr = partition_expr if partition_expr is not None else CONFIG.get('partition_col', '')
    
    def capacity_calculator(self,sheet : pd.DataFrame) -> float:
        capacity_val = float(sheet.iloc[-11:].sum()) / 6.0
        return capacity_val
    
    def fit(self, X=None, y=None):
        return self

    def transform(self, X=None):
        """X: mapping experiment_name -> Path or list[Path]

        For each file: compute `capacity` from 4th sheet's
        'Discharge Capacity (Ah)' column (the 11th-from-last value divided by 6),
        build partition columns via `extract_partitions`, then write the data
        as parquet under `self.lake_dir` using partition folder layout.
        Returns a dict mapping experiment_name -> list of written parquet Paths.
        """
        if X is None:
            return {}

        written = {}
        self.lake_dir.mkdir(parents=True, exist_ok=True)

        for experiment_name, paths in X.items():
            files = paths if isinstance(paths, (list, tuple)) else [paths]
            written[experiment_name] = []

            for file_path in files:
                file_path = Path(file_path)
                if not file_path.exists():
                    continue

                # compute capacity from 4th sheet (sheet_name=3)
                try:
                    sheet_df = pd.read_excel(file_path, sheet_name=3)
                except Exception:
                    # skip files that cannot be read
                    continue

                if 'Discharge Capacity (Ah)' not in sheet_df.columns:
                    continue

                ser = sheet_df['Discharge Capacity (Ah)'].dropna()
                if len(ser) < 11:
                    continue

                try:
                    capacity_val = self.capacity_calculator(ser)
                except Exception:
                    continue

                # read data to write (use same sheet as capacity or fallback)
                try:
                    data_df = pd.read_excel(file_path, sheet_name=1)
                except Exception:
                    data_df = pd.DataFrame({'__source__': [str(file_path)]})

                # apply partition expression to data_df
                data_df, partition_cols, _ = extract_partitions(data_df, self.partition_expr)

                # attach experiment and capacity columns for partitioning
                data_df['experiment_name'] = experiment_name
                data_df['capacity'] = capacity_val

                partition_by = partition_cols + ['experiment_name', 'capacity']

                # write to delta lake (table root at self.lake_dir)
                try:
                    write_deltalake(str(self.lake_dir), data_df, mode='append', partition_by=partition_by)
                except Exception as e:
                    print(f"Failed to write {file_path} to delta lake:")
                    print(f"Error: {e}")
                    continue

                # record written partition directory path
                out_dir = self.lake_dir
                for col in partition_by:
                    val = data_df.iloc[0].get(col)
                    out_dir = out_dir / f"{col}={val}"
                written[experiment_name].append(out_dir)

        return written