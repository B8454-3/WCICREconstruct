from sklearn.pipeline import Pipeline

from experiment4_experiment_datalake_formula.config import CONFIG
from utils.DeltaLakeLoader import DeltaLakeLoader
from utils.ICPlot import ICPlot



if __name__ == '__main__':

    partition = [("data", "=", "IC_charge_totalvariation0.4"),
                 ("experiment_name", "=", 'B005'),
                 ('index','=',0)]

    pipe = Pipeline([
            ("loader", DeltaLakeLoader(CONFIG['IC_data_dir'])),
            ("plotter",ICPlot(colorscale='Reds', group_by_column='capacity'))
        ])
    fig = pipe.fit_transform(X=partition)
    fig.write_html('IC_charge_totalvariation0.4foracc.html', include_plotlyjs='cdn')
    fig.show()