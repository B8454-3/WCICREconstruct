from sklearn.pipeline import Pipeline
from experiment1_IC_extraction.ICPlot import ICPlot
from experiment1_IC_extraction.config import CONFIG
from experiment1_IC_extraction.DeltaLakeLoader import DeltaLakeLoader



if __name__ == '__main__':

    partition = [("data", "=", "IC_charge_totalvariation0.3"),
                 ("experiment_name", "=", 'B001'),
                 ('index','=',0)]

    pipe = Pipeline([
            ("loader", DeltaLakeLoader(CONFIG['IC_data_dir'])),
            ("plotter",ICPlot(colorscale='Reds', group_by_column='capacity'))
        ])
    fig = pipe.fit_transform(X=partition)
    fig.write_html('IC_charge_totalvariation0.3.html', include_plotlyjs='cdn')
    fig.show()