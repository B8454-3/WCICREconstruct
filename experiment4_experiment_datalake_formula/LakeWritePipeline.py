### convert experiment data files to parquet and store in delta-lake style folder
### 包含3个步骤：
### 1.FolderScanner 扫描指定目录，递归查找包含目标名称的子文件夹
### 通过config中的base_dir和target_folder_name参数指定
### 2.ExperimentDataLoader 读取指定文件夹下所有文件，根据文件名提取实验名称，将文件名相同的实验文件映射到一个列表中
### 通过FolderScanner的输出作为输入
### 3.ParquetConverter 将实验文件转换为parquet格式，并存储到指定的delta-lake风格的文件夹中
### 通过ExperimentDataLoader的输出作为输入，
### 并使用config中的lake_dir和partition_col参数指定存储位置和分区列
### 修改的几个关键点位：
### 1.Config
### 2.ParquetConverter中指定的partition_by
from sklearn.pipeline import Pipeline
import pandas as pd

from experiment4_experiment_datalake_formula.config import CONFIG
from utils.ExperimentDataLoader import ExperimentDataLoader
from utils.FolderScanner import FolderScanner
from utils.ParquetConverter import ParquetConverter
class ParquetConverterforacc(ParquetConverter):
    def __init__(self, lake_dir: str = None, partition_expr: str = None):
        super().__init__(lake_dir, partition_expr)
    
    def capacity_calculator(self, sheet: pd.DataFrame) -> float:
        # determine capacity by looking backwards from end
        # if last row is zero, use last 11 rows sum / 6 (existing behavior)
        # otherwise find the last non-zero value, then take that index and
        # include the 12 values preceding it (inclusive), sum them and divide by 6
        if sheet.iloc[-1] <= 1:
            capacity_val = float(sheet.iloc[-11:].sum()) / 6.0
            print('caculate capacity from last 11 values',capacity_val)
            return capacity_val
        # locate last non-zero entry
        # reverse order to search
        nonzeros = sheet.iloc[::-1].lt(1)
        if not nonzeros.any():
            return 0.0
        print(nonzeros)
        
        # index in reversed frame
        rev_idx = nonzeros.idxmax()
        print(rev_idx)
        # convert to original index position
        pos = rev_idx
        start = max(0, pos - 11)
        capacity_val = float(sheet.iloc[start:pos + 1].sum()) / 6.0
        print('caculate capacity from last non-zero value',capacity_val)
        return capacity_val

if __name__ == '__main__':
    # scanner = FolderScanner(CONFIG['base_dir'], CONFIG['target_folder_name'])
    # data_loader = ExperimentDataLoader()
    # par_cov = ParquetConverter(CONFIG['lake_dir'], CONFIG.get('partition_col', ''))
    # matched_folders = scanner.fit_transform(X=None)
    # experiment_files = data_loader.fit_transform(matched_folders)
    # parquet_paths = par_cov.fit_transform(experiment_files)
    pipe = Pipeline([
        ("scanner", FolderScanner(CONFIG['base_raw_data_dir'], CONFIG['target_folder_name'])),
        ("data_loader", ExperimentDataLoader()),
        ("par_cov", ParquetConverterforacc(CONFIG['raw_data_dir'], CONFIG.get('partition_col', ''))),
    ])
    pipe.fit_transform(X=None)
    print('CONFIG =', CONFIG)
    # print('Matched folders:', matched_folders)
    # print('Experiment files mapping:', experiment_files)
    # print('Parquet paths mapping:', parquet_paths)
