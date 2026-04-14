from sklearn.pipeline import Pipeline

from experiment3_Contour_reconstruction_from_IC.config import CONFIG
from experiment3_Contour_reconstruction_from_IC.ICScatterPlot import ICScatterPlot
from experiment3_Contour_reconstruction_from_IC.ICSurfacePlot import ICSurfacePlot
from experiment3_Contour_reconstruction_from_IC.ICSurfacePlotColor import ICSurfacePlotColor
from utils.DeltaLakeLoader import DeltaLakeLoader

if __name__ == '__main__':
    partition = [("data", "=", "IC_charge_totalvariation0.4"),
                 ("experiment_name", "=", 'B005'),
                 ('index','=',0)]

    pipe = Pipeline([
            ("loader", DeltaLakeLoader(CONFIG['IC_data_dir'])),
            ("contourplot", ICSurfacePlot())
        ])
    fig = pipe.fit_transform(X=partition)
    fig.write_html('IC_charge_surfaceplot_cubic.html', include_plotlyjs='cdn')
    fig.show()
    