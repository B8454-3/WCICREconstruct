from sklearn.base import BaseEstimator, TransformerMixin
from pathlib import Path
class ExperimentDataLoader(BaseEstimator, TransformerMixin):
    """Given an iterable of folder Paths, produce a mapping from experiment
    object name (file stem) to file Path or list of Paths if duplicates exist.
    """
    def __init__(self):
        pass

    def fit(self, X=None, y=None):
        return self

    def transform(self, X=None):
        files_by_experiment = {}
        if X is None:
            return files_by_experiment

        for folder_or_file in X:
            path_obj = Path(folder_or_file)
            if path_obj.is_dir():
                for entry in path_obj.iterdir():
                    if entry.is_file():
                        experiment_name = entry.stem
                        existing = files_by_experiment.get(experiment_name)
                        if existing is None:
                            files_by_experiment[experiment_name] = entry
                        else:
                            if isinstance(existing, list):
                                existing.append(entry)
                            else:
                                files_by_experiment[experiment_name] = [existing, entry]
            elif path_obj.is_file():
                experiment_name = path_obj.stem
                existing = files_by_experiment.get(experiment_name)
                if existing is None:
                    files_by_experiment[experiment_name] = path_obj
                else:
                    if isinstance(existing, list):
                        existing.append(path_obj)
                    else:
                        files_by_experiment[experiment_name] = [existing, path_obj]

        return files_by_experiment