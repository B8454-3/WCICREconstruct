import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
import numpy as np
from collections import defaultdict
from deltalake import write_deltalake


# Class-based factory + decorator registration for ICCompute implementations
class ICComputeFactory:
    def __init__(self):
        self._registry = {}

    def register(self, name: str):
        """Decorator to register an ICCompute class under `name`.

        Usage example: decorate a class with
            @IC_COMPUTE_FACTORY.register('savitzky')
        """
        def decorator(cls):
            self._registry[name] = cls
            return cls
        return decorator

    def create(self, name: str, *args, **kwargs):
        try:
            cls = self._registry[name]
        except KeyError:
            available = ', '.join(sorted(self._registry.keys()))
            raise KeyError(f"Unknown ICCompute '{name}'. Available: {available}")
        return cls(*args, **kwargs)

    def list(self):
        return sorted(self._registry.keys())


# single shared factory instance
IC_COMPUTE_FACTORY = ICComputeFactory()


class ICCompute_Base(BaseEstimator, TransformerMixin):
    """Base class for ICCompute implementations. Handles common data processing logic."""
    
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge'):
        self.data_label = data_label
        self.delta_lake_path = delta_lake_path

    def fit(self, X=None, y=None):
        return self
    
    def df_filter(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df[df['Step Index'].isin([5, 10])]
        df = df[df['Voltage (V)'] <= 4.1999]
        return df
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Compute dQ and dV arrays from q and v arrays.
        
        Subclasses must implement this to provide their specific differentiation method.
        """
        raise NotImplementedError("Subclasses must implement compute_dq_dv")
    def write_to_delta_lake(self, lake_dir=None,
                            result: pd.DataFrame = None,
                            partition_by=['experiment','data','experiment_name','capacity','index']):
        target_lake_dir = lake_dir or self.delta_lake_path
        write_deltalake(target_lake_dir, result, mode='append', partition_by=partition_by)
    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X
        df = self.df_filter(df)
        required = ['Voltage (V)', 'Charge Capacity (Ah)', 'experiment', 'experiment_name', 'capacity']
        for c in required:
            if c not in df.columns:
                raise ValueError(f"missing required column: {c}")
        parts = []
        counters = defaultdict(int)
        group_cols = ['capacity']
        for _, grp in df.groupby(group_cols, sort=False):
            cycles = []
            current_cycle = []
            prev_v = float('inf')
            for _, row in grp.iterrows():
                v = row['Voltage (V)']
                if v < prev_v - 0.02:
                    if current_cycle:
                        cycles.append(pd.DataFrame(current_cycle))
                    current_cycle = []
                current_cycle.append(row)
                prev_v = v
            if current_cycle:
                cycles.append(pd.DataFrame(current_cycle))

            for cycle in cycles:
                q = cycle['Charge Capacity (Ah)'].astype(float).values
                v = cycle['Voltage (V)'].astype(float).values
                dQ, dV = self.compute_dq_dv(q, v)
                with np.errstate(divide='ignore', invalid='ignore'):
                    ic_vals = dQ / dV

                ic_df = pd.DataFrame({
                    'V': cycle['Voltage (V)'],
                    'IC': ic_vals,
                    'experiment': cycle['experiment'],
                    'experiment_name': cycle['experiment_name'],
                    'capacity': cycle['capacity'],
                    'Date Time': cycle['Date Time']
                })
                ic_df = ic_df.dropna(subset=['IC']).reset_index(drop=True)
                ic_df['data'] = self.data_label
                capacity_value = cycle['capacity'].iat[0]
                idx = counters[capacity_value]
                ic_df['index'] = idx
                counters[capacity_value] += 1
                parts.append(ic_df)

        if parts:
            result = pd.concat(parts, ignore_index=True)
        else:
            result = pd.DataFrame(columns=['V','IC','experiment','experiment_name','capacity','data','index'])

        self.write_to_delta_lake(result=result)
        
        return result


@IC_COMPUTE_FACTORY.register('first_order_pointfixed')
class ICCompute_FirstOrder_PointFixed(ICCompute_Base):
    """First-order differentiation with point-fixed cycle splitting."""
    
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        dQ = np.diff(q)
        dV = np.diff(v)
        return dQ, dV


@IC_COMPUTE_FACTORY.register('savitzky')
class ICCompute_SavitzkyGolay(ICCompute_Base):
    """Savitzky-Golay filtering before differentiation."""
    
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge', window_length: int = 11, polyorder: int = 3):
        super().__init__(delta_lake_path, data_label)
        self.window_length = window_length
        self.polyorder = polyorder

    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        try:
            from scipy.signal import savgol_filter
        except Exception as e:
            raise ImportError('scipy is required for Savitzky-Golay filtering') from e

        n = len(q)
        wl = self.window_length
        if wl >= n:
            wl = n if n % 2 == 1 else n - 1
        if wl < 3:
            dQ = np.diff(q)
            dV = np.diff(v)
        else:
            po = min(self.polyorder, wl - 1)
            q_s = savgol_filter(q, wl, po, mode='interp')
            v_s = savgol_filter(v, wl, po, mode='interp')
            with np.errstate(divide='ignore', invalid='ignore'):
                dQ = np.gradient(q_s, v_s)
                dV = np.gradient(v_s, v_s)
        return dQ, dV

@IC_COMPUTE_FACTORY.register('total_variation')
class ICCompute_TotalVariation(ICCompute_Base):
    """Total variation denoising before differentiation."""
    
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge', weight: float = 0.1):
        super().__init__(delta_lake_path, data_label)
        self.weight = weight

    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        try:
            from skimage.restoration import denoise_tv_chambolle
        except Exception as e:
            raise ImportError('scikit-image is required for TV denoising (skimage)') from e

        if len(q) < 3:
            dQ = np.diff(q)
            dV = np.diff(v)
        else:
            q_tv = denoise_tv_chambolle(q, weight=self.weight, eps=1e-6)
            v_tv = denoise_tv_chambolle(v, weight=self.weight, eps=1e-6)
            with np.errstate(divide='ignore', invalid='ignore'):
                dQ = np.gradient(q_tv, v_tv)
                dV = np.gradient(v_tv, v_tv)
        return dQ, dV

@IC_COMPUTE_FACTORY.register('kalman')
class ICCompute_Kalman(ICCompute_Base):
    """Kalman filtering before differentiation."""
    
    def __init__(self, delta_lake_path, data_label: str = 'IC_charge', process_var: float = 1e-5, meas_var: float = 1e-3):
        super().__init__(delta_lake_path, data_label)
        self.process_var = process_var
        self.meas_var = meas_var

    @staticmethod
    def _kalman_filter_1d(z, process_var, meas_var):
        n = len(z)
        xhat = np.zeros(n)
        P = np.zeros(n)
        xhatminus = np.zeros(n)
        Pminus = np.zeros(n)
        K = np.zeros(n)

        xhat[0] = z[0]
        P[0] = 1.0

        for k in range(1, n):
            xhatminus[k] = xhat[k-1]
            Pminus[k] = P[k-1] + process_var

            K[k] = Pminus[k] / (Pminus[k] + meas_var)
            xhat[k] = xhatminus[k] + K[k] * (z[k] - xhatminus[k])
            P[k] = (1 - K[k]) * Pminus[k]

        return xhat

    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if len(q) < 2:
            dQ = np.diff(q)
            dV = np.diff(v)
        else:
            q_k = self._kalman_filter_1d(q, self.process_var, self.meas_var)
            v_k = self._kalman_filter_1d(v, self.process_var, self.meas_var)
            with np.errstate(divide='ignore', invalid='ignore'):
                dQ = np.gradient(q_k, v_k)
                dV = np.gradient(v_k, v_k)
        return dQ, dV

@IC_COMPUTE_FACTORY.register('three_point')
class ICCompute_ThreePoint(ICCompute_Base):
    """Three-point central difference."""
    
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        dQ = (np.roll(q, -1) - np.roll(q, 1)) / 2
        dV = (np.roll(v, -1) - np.roll(v, 1)) / 2
        return dQ, dV

@IC_COMPUTE_FACTORY.register('five_point')
class ICCompute_FivePoint(ICCompute_Base):
    """Five-point central difference."""
    
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        dQ = (-np.roll(q, 2) + 8*np.roll(q, 1) - 8*np.roll(q, -1) + np.roll(q, -2)) / 12
        dV = (-np.roll(v, 2) + 8*np.roll(v, 1) - 8*np.roll(v, -1) + np.roll(v, -2)) / 12
        return dQ, dV
    
@IC_COMPUTE_FACTORY.register('fourier')
class ICCompute_Fourier(ICCompute_Base):
    """Fourier spectral differentiation."""
    
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n = len(q)
        if n < 3:
            dQ = np.diff(q)
            dV = np.diff(v)
        else:
            dv = np.mean(np.diff(v))
            fq = np.fft.fft(q)
            k = 2 * np.pi * np.fft.fftfreq(n)
            dq_idx = np.fft.ifft(1j * k * fq).real
            dQ = dq_idx / dv
            dV = np.gradient(v, v)
        return dQ, dV

@IC_COMPUTE_FACTORY.register('first_order')
class ICCompute_FirstOrder(ICCompute_Base):
    """Standard first-order differentiation."""
    
    def compute_dq_dv(self, q: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        dQ = np.diff(q)
        dV = np.diff(v)
        return dQ, dV