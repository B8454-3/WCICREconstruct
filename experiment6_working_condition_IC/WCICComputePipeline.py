from sklearn.pipeline import Pipeline
import itertools
import numpy as np

from experiment2_IC_extraction_from_acc.config import CONFIG
from utils.DeltaLakeLoader import DeltaLakeLoader
from utils.ICCompute import IC_COMPUTE_FACTORY, ICCompute_TotalVariation
class ICComputeTVforacc(ICCompute_TotalVariation):
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge',index=None):
        super().__init__(delta_lake_path, data_label, weight= 0.3)
        self.index = index
    def df_filter(self, df):
        df = df[df['Step Index'].isin(self.index)]
        df = df[df['Voltage (V)'] <= 4.1999]
        return df

def get_list_by_count_match(count):
    """
    使用Python 3.10+的match-case模式匹配
    """
    match count:
        case 0:
            return [5, 10]
        case count if 1 <= count <= 6:
            return [18, 23]
        case count if 7 <= count <= 13:
            return [10, 15]
        case count if 14 <= count <= 27:
            return [13, 18]
        case count if 28 <= count <= 34:
            return [13, 19, 25, 31, 36]
        case _:
            return []

if __name__ == '__main__':
    # 示例：使用 DeltaTable 风格的 filters 列表
    # 例如按 batt_id 属于列表过滤
    experiment_name = [2]
    battery = ['B005']
    capacity_right = np.arange(19.1, 15.1, -0.01).tolist()
    capacity_left = [i-0.01 for i in capacity_right]
    #ICCompute = IC_COMPUTE_FACTORY.create('kalman', CONFIG['IC_data_dir'], data_label='IC_charge_totalvariation0.1')

    for combo in itertools.product(experiment_name, battery):
        count = 0
        for i in range(len(capacity_left)):
            stepindex = get_list_by_count_match(count)
            partition = [("data", "=", "raw"), 
                        ("experiment", "=", combo[0]), 
                        ("experiment_name", "=", combo[1]),
                        ("capacity", ">=", capacity_left[i]),
                        ("capacity", "<=", capacity_right[i])] 
            try:
                pipe = Pipeline([ ("loader", DeltaLakeLoader(CONFIG['raw_data_dir'])), 
                        ("ic_computer", ICComputeTVforacc(CONFIG['IC_data_dir'], data_label='IC_charge_totalvariation0.3',index=stepindex))])
                df = pipe.fit_transform(X=partition)
                count += 1
            except:
                print(f"no capacity between: {capacity_left[i], capacity_right[i]}")
                print('combo:',combo[0],combo[1])
                print(count,stepindex)

    # partition = [("data", "=", "raw"), ("experiment_name", "=", 'B001'),('capacity','=',18.817370000905353)]
    # df = pipe.fit_transform(X=partition)
