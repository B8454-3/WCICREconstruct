from sklearn.base import BaseEstimator, TransformerMixin
import pandas as pd
import numpy as np
import scipy.interpolate as interp
import plotly.graph_objects as go

class ICSurfacePlot(BaseEstimator, TransformerMixin):
    def __init__(self):
        pass
    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame):
        """
        X: DataFrame from DeltaLakeLoader, columns: V, IC, experiment, experiment_name, capacity, data, index
        Plot 3D surface plot of IC, V, capacity using Plotly Surface after gridding
        Returns: Plotly Figure object
        """
        required = ['V', 'IC', 'capacity']
        for c in required:
            if c not in X.columns:
                raise ValueError(f"missing required column: {c}")
        
        # Extract IC, V, and capacity values
        ic = X['IC'].values.astype(float)
        v = X['V'].values.astype(float)
        cap = X['capacity'].values.astype(float)
        
        # Create grid
        ic_min, ic_max = ic.min(), ic.max()
        v_min, v_max = v.min(), v.max()
        cap_min, cap_max = cap.min(), cap.max()
        xi = np.linspace(ic_min, ic_max, 100)
        yi = np.linspace(v_min, v_max, 100)
        zi = np.linspace(cap_min, cap_max, 100)

        YI, ZI = np.meshgrid(yi, zi)
        
        # Interpolate on grid
        xi = interp.griddata((v, cap), ic, (YI, ZI), method='cubic')
        
        # Create 3D surface plot
        fig = go.Figure(data=go.Surface(
            x=ZI,
            y=YI,
            z=xi,
            surfacecolor=ZI,
            colorscale='Viridis'
        ))
        
        # Update layout
        fig.update_layout(
            title='Capacity 3D Surface Plot',
            scene=dict(
                xaxis_title='Capacity',
                yaxis_title='V',
                zaxis_title='IC',
                #xaxis=dict(autorange='reversed')  # Reverse z-axis direction
            ),
            width=800,
            height=600
        )
        
        # Show the plot
        
        return fig