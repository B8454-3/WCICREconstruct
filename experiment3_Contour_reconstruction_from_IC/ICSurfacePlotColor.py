from sklearn.base import BaseEstimator, TransformerMixin
import pandas as pd
import numpy as np
import scipy.interpolate as interp
import plotly.graph_objects as go


class ICSurfacePlotColor(BaseEstimator, TransformerMixin):
    def __init__(self):
        pass
    
    def _capacity_group_boundaries(self,capacities: np.ndarray):
        """Return boundary indices for capacity groups based on the get_list_by_count_match rules."""
        group_sizes = [1, 6, 7, 14, 7]
        total = len(capacities)
        boundaries = [0]
        idx = 0
        for size in group_sizes:
            if idx >= total:
                break
            idx = min(idx + size, total)
            boundaries.append(idx)
        if boundaries[-1] < total:
            boundaries.append(total)
        return boundaries


    def _make_grouped_palette(self):
        """Return a palette of base colors for each group."""
        return [
            "rgb(214, 39, 40)",  # red
            "rgb(31, 119, 180)",  # blue
            "rgb(44, 160, 44)",  # green
            "rgb(148, 103, 189)", # purple
            "rgb(255, 127, 14)",  # orange
        ]


    def _colorscale_from_group_boundaries(self,boundaries: list[int], palette: list[str]):
        """Build a colorscale where each group boundary is a stop.

        The colorscale is built such that each group gets a distinct color, and the
        positions are scaled according to group size.
        """
        if len(boundaries) < 2 or boundaries[-1] == 0:
            return 'Viridis'

        total = boundaries[-1]
        stops = []
        for gi, b in enumerate(boundaries):
            pos = 1.0 - (b / total)
            color = palette[gi % len(palette)]
            stops.append((pos, color))

        stops.sort(key=lambda x: x[0])
        return [[p, c] for p, c in stops]


    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame):
        """Plot a 3D surface with capacity segmented coloring.

        The colorscale is defined by grouping the sorted capacities according to
        the ranges implied by get_list_by_count_match (count-based grouping).
        """
        required = ['V', 'IC', 'capacity']
        for c in required:
            if c not in X.columns:
                raise ValueError(f"missing required column: {c}")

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

        # Interpolate IC on the V-capacity plane
        XI = interp.griddata((v, cap), ic, (YI, ZI), method='cubic')

        # Compute group boundaries based on capacity sorting
        caps_sorted = np.sort(np.unique(cap))[::-1]
        boundaries = self._capacity_group_boundaries(caps_sorted)

        # Build a colorscale where each boundary corresponds to a stop
        palette = self._make_grouped_palette()
        colorscale = self._colorscale_from_group_boundaries(boundaries, palette)

        # Create surface plot using the computed colorscale
        fig = go.Figure(data=go.Surface(
            x=ZI,
            y=YI,
            z=XI,
            surfacecolor=ZI,
            colorscale=colorscale,
            cmin=cap_min,
            cmax=cap_max,
        ))

        fig.update_layout(
            title='Capacity 3D Surface Plot (grouped colorscale)',
            scene=dict(
                xaxis_title='Capacity',
                yaxis_title='V',
                zaxis_title='IC',
            ),
            width=800,
            height=600
        )

        return fig