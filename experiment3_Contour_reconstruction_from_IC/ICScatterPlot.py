from sklearn.base import BaseEstimator, TransformerMixin
import pandas as pd
import plotly.graph_objects as go

class ICScatterPlot(BaseEstimator, TransformerMixin):
    def __init__(self):
        pass
    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame):
        """
        X: DataFrame from DeltaLakeLoader, columns: V, IC, experiment, experiment_name, capacity, data, index
        Plot 3D scatter plot of IC, V, capacity using Plotly Scatter3d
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
        
        # Create 3D scatter plot
        fig = go.Figure(data=go.Scatter3d(
            x=ic,
            y=v,
            z=cap,
            mode='markers',
            marker=dict(
                size=5,
                color=cap,
                colorscale='Viridis',
                showscale=True
            )
        ))
        
        # Update layout
        fig.update_layout(
            title='Capacity 3D Scatter Plot',
            scene=dict(
                xaxis_title='IC',
                yaxis_title='V',
                zaxis_title='Capacity',
                zaxis=dict(autorange='reversed')  # Reverse z-axis direction
            ),
            width=800,
            height=600
        )
        
        # Show the plot
        
        return fig