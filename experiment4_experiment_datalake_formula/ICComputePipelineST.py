from sklearn.pipeline import Pipeline
import itertools

from deltalake import write_deltalake
import pandas as pd

from experiment4_experiment_datalake_formula.configforst import CONFIG
from utils.DeltaLakeLoader import DeltaLakeLoader
from utils.ICCompute import ICCompute_TotalVariation
class ICComputeTVforst(ICCompute_TotalVariation):
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge',index=None):
        super().__init__(delta_lake_path, data_label, weight= 0.3)
        self.index = index

    def write_to_delta_lake(self, lake_dir = CONFIG['IC_data_dir'], 
                            result: pd.DataFrame = None,
                            partition_by=['experiment_name','capacity','index']):
        write_deltalake(lake_dir, result, mode='append', partition_by=partition_by)

if __name__ == '__main__':
    # 示例：使用 DeltaTable 风格的 filters 列表
    # 例如按 batt_id 属于列表过滤
    experiment_name = [1]
    battery = ['B001', 'B002', 'B003', 'B004']


    pipe = Pipeline([ ("loader", DeltaLakeLoader(CONFIG['raw_data_dir'])), 
                     ("ic_computer", ICComputeTVforst(CONFIG['IC_data_dir'], data_label='IC_charge_totalvariation0.3'))
    ])
    for combo in itertools.product(experiment_name, battery):
        partition = [("data", "=", "raw"), ("experiment", "=", combo[0]), ("experiment_name", "=", combo[1])]
        df = pipe.fit_transform(X=partition)

    # partition = [("data", "=", "raw"), ("experiment_name", "=", 'B001'),('capacity','=',18.817370000905353)]
    # df = pipe.fit_transform(X=partition)
