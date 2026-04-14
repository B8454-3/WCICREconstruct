from sklearn.base import BaseEstimator, TransformerMixin
from pathlib import Path
class FolderScanner(BaseEstimator, TransformerMixin):
    """Scan a base directory and return subfolders whose names contain a
    target substring.
    """
    def __init__(self, base_dir: str, target_name: str):
        self.base_dir = Path(base_dir)
        self.target_name = target_name

    def fit(self, X=None, y=None):
        return self

    def transform(self, X=None):
        """If `X` is provided (string or Path), it overrides `self.target_name`.
        Returns a list of Path objects for matching subfolders (recursive).
        """
        if isinstance(X, (str, Path)) and X:
            override_name = str(X)
        else:
            override_name = self.target_name

        if not self.base_dir.exists():
            raise FileNotFoundError(f"Base directory not found: {self.base_dir}")

        matched_folders = []
        for candidate in self.base_dir.rglob('*'):
            if candidate.is_dir() and override_name in candidate.name:
                print(candidate)
                matched_folders.append(candidate)

        return matched_folders