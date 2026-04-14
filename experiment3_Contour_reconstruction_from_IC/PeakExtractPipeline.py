from pathlib import Path

from sklearn.pipeline import Pipeline

from experiment3_Contour_reconstruction_from_IC.config import CONFIG
from utils.BinaryRegression import BinaryRegression
from utils.DeltaLakeLoader import DeltaLakeLoader
from utils.PeakExtract import PeakExtract
from utils.RegressionPlot import RegressionPlot


def build_peakextract_pipeline() -> Pipeline:
    return Pipeline([
        ('loader', DeltaLakeLoader(CONFIG['IC_data_dir'])),
        ('peak', PeakExtract()),
        ('regression', BinaryRegression()),
        ('regplot', RegressionPlot()),
    ])


if __name__ == '__main__':
    partition = [
        ('data', '=', 'IC_charge_totalvariation0.3'),
        ('experiment_name', '=', 'B001'),
        ('index', '=', 0),
    ]

    pipeline = build_peakextract_pipeline()

    # 默认路径：只执行 pipeline，不落盘模型。
    figure = pipeline.fit_transform(X=partition)
    figure.show()

    # 如需落盘 fit 后的模型，可显式导出：
    should_export_model = False
    if should_export_model:
        model_path = Path(__file__).with_name('peakextract_regression.pkl')
        pipeline.named_steps['regression'].export_model(str(model_path))
        print(f'Model exported to {model_path}')
