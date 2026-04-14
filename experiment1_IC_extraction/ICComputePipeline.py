from sklearn.pipeline import Pipeline
import itertools

from experiment1_IC_extraction.ICCompute import IC_COMPUTE_FACTORY
from experiment1_IC_extraction.DeltaLakeLoader import DeltaLakeLoader
from experiment1_IC_extraction.config import CONFIG
if __name__ == '__main__':
    # 示例：使用 DeltaTable 风格的 filters 列表
    # 例如按 batt_id 属于列表过滤
    experiment_name = [1]
    battery = ['B001', 'B002', 'B003', 'B004']

    ICCompute = IC_COMPUTE_FACTORY.create('total_variation', CONFIG['IC_data_dir'], data_label='IC_charge_totalvariation0.3')

    pipe = Pipeline([ ("loader", DeltaLakeLoader(CONFIG['raw_data_dir'])), 
                     ("ic_computer", ICCompute)
    ])
    for combo in itertools.product(experiment_name, battery):
        partition = [("data", "=", "raw"), ("experiment", "=", combo[0]), ("experiment_name", "=", combo[1])]
        df = pipe.fit_transform(X=partition)

    # partition = [("data", "=", "raw"), ("experiment_name", "=", 'B001'),('capacity','=',18.817370000905353)]
    # df = pipe.fit_transform(X=partition)
