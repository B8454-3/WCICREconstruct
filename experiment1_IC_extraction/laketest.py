import pandas as pd
from deltalake import write_deltalake, DeltaTable
import numpy as np
import os

from experiment1_IC_extraction.config import CONFIG
partition = [("data","=","IC_charge_totalvariation0.1")]
dt = DeltaTable(CONFIG['IC_data_dir'])
pa_table = dt.to_pyarrow_table(filters=partition)
df = pa_table.to_pandas()
print(df.head())
