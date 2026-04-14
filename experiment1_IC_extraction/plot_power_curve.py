#!/usr/bin/env python3
import os
import numpy as np
from scipy.stats import norm
import plotly.graph_objects as go


def power_two_sided_z(delta, sigma, n, alpha=0.05):
    se = sigma / np.sqrt(n)
    z = norm.ppf(1 - alpha / 2)
    ncp = delta / se
    power = norm.cdf(ncp - z) + (1 - norm.cdf(ncp + z))
    return power


def main():
    sigma = 0.0173
    n = 35
    alpha = 0.05
    target_delta = 0.01

    deltas = np.linspace(0.0, 0.015, 301)
    powers = power_two_sided_z(deltas, sigma, n, alpha)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=deltas, y=powers, mode='lines', name='Power'))

    # 标记目标差异和对应功效
    p_target = power_two_sided_z(target_delta, sigma, n, alpha)
    fig.add_vline(x=target_delta, line=dict(color='red', dash='dash'))
    fig.add_annotation(x=target_delta, y=1.0, xref='x', yref='paper',
                       text=f'目标差异={target_delta}', showarrow=False,
                       xanchor='left', yanchor='bottom', font=dict(size=32, color='red'))
    fig.add_trace(go.Scatter(x=[target_delta], y=[p_target], mode='markers+text',
                             text=[f'{p_target:.3f}'], textposition='bottom right',
                             textfont=dict(size=32),
                             marker=dict(size=10, color='red'), name='目标点'))

    fig.update_layout(title=dict(text=f'样本量 n={n} 的功效曲线 (σ={sigma}, α={alpha})', font=dict(size=24)),
                      xaxis=dict(title='效应大小 (差异)', title_font=dict(size=32)),
                      yaxis=dict(title='功效 (1-β)', title_font=dict(size=32), range=[0, 1]))

    out = os.path.join(os.path.dirname(__file__), 'power_curve_n800.html')
    fig.write_html(out, include_plotlyjs='cdn')
    fig.show()
    print('已生成：', out)


if __name__ == '__main__':
    main()
