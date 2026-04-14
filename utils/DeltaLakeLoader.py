import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from deltalake import DeltaTable
from typing import List, Optional

class DeltaLakeLoader(BaseEstimator, TransformerMixin):
    """
    用 DeltaTable 读取全量，然后用 pandas 过滤 batt_ids
    输出: pandas.DataFrame
    """
    def __init__(self, delta_lake_path: str):
        """
        partition: optional list of filter tuples compatible with
        DeltaTable.to_pyarrow_table(filters=...), e.g.
        [("country", "in", ["US", "CA"]), ("year", ">", 2022)]
        """
        self.delta_lake_path = str(delta_lake_path)
    def fit(self, X=None, y=None):
        return self

    def transform(self, X=None) -> pd.DataFrame:
        self.partition = X
        dt = DeltaTable(self.delta_lake_path)
        # Let DeltaTable apply the filters at read time if provided
        if self.partition:
            pa_table = dt.to_pyarrow_table(filters=self.partition)
        else:
            pa_table = dt.to_pyarrow_table()
        pa_table = pa_table.sort_by([("Date Time", "ascending")])
        df = pa_table.to_pandas()
        return df

if __name__ == '__main__':
    from experiment1_IC_extraction.config import CONFIG

    partition = [("experiment_name", "=", 'B001'), ("capacity", '=', 18.817370000905353)]
    loader = DeltaLakeLoader(CONFIG['raw_data_dir'])
    df = loader.fit_transform(X=partition)
    df.to_excel('data_output.xlsx', index=False)
    print("Data saved to data_output.xlsx")
