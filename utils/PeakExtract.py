import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class PeakExtract(BaseEstimator, TransformerMixin):
    def __init__(self, data_label: str = 'IC_charge'):
        self.data_label = data_label

    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        required = ['capacity', 'IC', 'V']
        for column in required:
            if column not in X.columns:
                raise ValueError(f"missing required column: {column}")

        peak_index = X.groupby('capacity')['IC'].idxmax()
        peaks = X.loc[peak_index, ['capacity', 'IC', 'V']].reset_index(drop=True)
        return peaks.rename(columns={'IC': 'peak_IC', 'V': 'peak_V'})
