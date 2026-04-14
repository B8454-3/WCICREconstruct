
import plotly.graph_objects as go
import numpy as np
import plotly.colors as pc
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

class ICPlot(BaseEstimator, TransformerMixin):
    def __init__(self, colorscale='Coolwarm', group_by_column=None):
        self.colorscale = colorscale
        self.group_by_column = group_by_column
    def fit(self, X=None, y=None):
        return self

    def transform(self, X: pd.DataFrame):
        """
        X: DataFrame from DeltaLakeLoader, columns: V, IC, experiment, experiment_name, capacity, data, index
        group_by_column: column to group by for plotting different curves
        Returns: plotly Figure
        """
        required = ['V', 'IC', 'experiment', 'experiment_name', 'capacity', 'data', 'index']
        for c in required:
            if c not in X.columns:
                raise ValueError(f"missing required column: {c}")
        if self.group_by_column not in X.columns:
            raise ValueError(f"group_by_column {self.group_by_column} not in columns")

        # Get capacity range for colorbar
        capacities = X['capacity'].unique()
        cap_min = capacities.min()
        cap_max = capacities.max()

        # Create figure
        fig = go.Figure()

        # Group by the specified column
        groups = X.groupby(self.group_by_column, sort=False)

        for name, group in groups:
            # Assume capacity is the same within group or take mean
            cap = group['capacity'].iat[0]
            # Normalize capacity to 0-1
            if cap_max > cap_min:
                norm_cap = (cap - cap_min) / (cap_max - cap_min)
            else:
                norm_cap = 0.5
            # Get color
            color = pc.sample_colorscale(self.colorscale, norm_cap)[0]

            # Sort group by V for smooth line
            group = group.sort_values('V')

            fig.add_trace(go.Scatter(
                x=group['V'],
                y=group['IC'],
                mode='lines',
                name=str(name),
                line=dict(color=color, width=0.5)
            ))

        # Add colorbar using a dummy invisible trace
        if cap_max > cap_min:
            dummy_x = np.linspace(cap_min, cap_max, 100)
            dummy_y = np.zeros_like(dummy_x)
            fig.add_trace(go.Scatter(
                x=dummy_x,
                y=dummy_y,
                mode='markers',
                marker=dict(
                    color=dummy_x,
                    colorscale=self.colorscale,
                    showscale=True,
                    colorbar=dict(
                        title='Capacity (Ah)',
                        tickvals=[cap_min, cap_max],
                        ticktext=[f'{cap_min:.2f}Ah', f'{cap_max:.2f}Ah'],
                        orientation='h',
                        y=-0.2,
                        len=0.5
                    )
                ),
                showlegend=False,
                visible=False  # Hide the dummy points
            ))

        fig.update_layout(
            yaxis_title="DQ/DV [Ah/V]",
            xaxis_title="V [V]",
            yaxis=dict(range=[0, 100],tickfont=dict(size=18)),
            font=dict(size=18),
            xaxis=dict(range=[3, 4.2], tickfont=dict(size=18)),
        )

        return fig
    
if __name__ == '__main__':
    from experiment1_IC_extraction.config import CONFIG
    from experiment1_IC_extraction.DeltaLakeLoader import DeltaLakeLoader
    partition = [("data", "=", "IC_charge_totalvariation0.3"),("experiment_name", "=", 'B001'),('index','=',0)]
    #partition = [("data", "=", "IC_charge_totalvariation0.1"),("experiment_name", "=", 'B001'),('index','=',0),('capacity','=',18.817370000905353)]
    loader = DeltaLakeLoader(CONFIG['IC_data_dir'])
    df = loader.fit_transform(X=partition)
    
    plotter = ICPlot(colorscale='Reds', group_by_column='capacity')
    fig = plotter.fit_transform(X=df)
    fig.write_html('IC_charge_totalvariation0.3.html', include_plotlyjs='cdn')
    fig.show()
    


    # Save to Excel
    #df.to_excel('IC_data_output.xlsx', index=False)
    #print("Data saved to IC_data_output.xlsx")
    