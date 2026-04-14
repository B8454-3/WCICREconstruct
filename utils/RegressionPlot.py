import pandas as pd
import plotly.graph_objects as go
from sklearn.base import BaseEstimator, TransformerMixin


class RegressionPlot(BaseEstimator, TransformerMixin):
    def __init__(self, actual_col='capacity', pred_col='capacity_pred'):
        self.actual_col = actual_col
        self.pred_col = pred_col

    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame):
        if X is None:
            return X

        required = [self.actual_col, self.pred_col]
        for column in required:
            if column not in X.columns:
                raise ValueError(f"missing required column: {column}")

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=X[self.actual_col],
            y=X[self.pred_col],
            mode='markers',
            name='predicted vs actual',
            marker=dict(size=6, opacity=0.7),
        ))

        min_val = min(X[self.actual_col].min(), X[self.pred_col].min())
        max_val = max(X[self.actual_col].max(), X[self.pred_col].max())
        fig.add_trace(go.Scatter(
            x=[min_val, max_val],
            y=[min_val, max_val],
            mode='lines',
            name='y=x',
            line=dict(color='black', dash='dash'),
        ))

        fig.update_layout(
            title='Actual vs Predicted Capacity',
            xaxis_title=self.actual_col,
            yaxis_title=self.pred_col,
            width=800,
            height=600,
        )
        return fig
