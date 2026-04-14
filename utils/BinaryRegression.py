import pickle

import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import LinearRegression


class BinaryRegression(BaseEstimator, TransformerMixin):
    def __init__(self, feature_cols=None, target_col='capacity'):
        self.feature_cols = feature_cols or ['peak_IC', 'peak_V']
        self.target_col = target_col
        self.model = LinearRegression()

    def fit(self, X=None, y=None):
        if X is None:
            return self

        required = self.feature_cols + [self.target_col]
        for column in required:
            if column not in X.columns:
                raise ValueError(f"missing required column: {column}")

        self.model.fit(X[self.feature_cols], X[self.target_col])
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        if X is None:
            return X

        for column in self.feature_cols:
            if column not in X.columns:
                raise ValueError(f"missing required column: {column}")

        X_out = X.copy()
        X_out[f'{self.target_col}_pred'] = self.model.predict(X_out[self.feature_cols])
        return X_out

    def export_model(self, file_path: str):
        with open(file_path, 'wb') as file:
            pickle.dump(self.model, file)
