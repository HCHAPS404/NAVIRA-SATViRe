"""Panel Dash operativo SAT-ViRe."""

from __future__ import annotations

import os

import dash
import plotly.graph_objs as go
import requests
from dash import dcc, html

API_URL = os.environ.get("SATVIRE_API_URL", "http://localhost:8000")
API_KEY = os.environ.get("SATVIRE_API_KEY", "devkey")

app = dash.Dash(__name__)
app.title = "SAT-ViRe | Panel"


def fetch_predictions():
    if os.environ.get("DASH_OFFLINE") == "1":
        return []
    r = requests.get(
        f"{API_URL}/api/v1/predictions/latest",
        headers={"X-API-Key": API_KEY},
        timeout=10,
    )
    r.raise_for_status()
    return r.json().get("items", [])


app.layout = html.Div(
    [
        html.H1("SAT-ViRe — Villarrica"),
        html.P("Semáforo operativo alineado a la Tabla 7 del informe NAVIRA."),
        dcc.Graph(id="graph"),
        dcc.Interval(id="tick", interval=60_000, n_intervals=0),
    ]
)


@app.callback(dash.Output("graph", "figure"), dash.Input("tick", "n_intervals"))
def refresh(_):
    items = fetch_predictions()
    if not items:
        fig = go.Figure()
        fig.update_layout(title="Sin predicciones aún (API o worker)")
        return fig
    xs = [p["time"] for p in items][::-1]
    ys = [p["probability_max"] for p in items][::-1]
    fig = go.Figure(data=[go.Scatter(x=xs, y=ys, mode="lines+markers", name="P máx.")])
    fig.update_layout(title="Probabilidad máxima por ciclo", yaxis_range=[0, 1])
    return fig


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DASH_PORT", "8050")), debug=False)
