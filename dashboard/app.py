"""Panel Dash operativo SAT-ViRe."""

from __future__ import annotations

import os
from datetime import datetime, timezone

import dash
import plotly.graph_objs as go
import requests
from dash import dcc, html

API_URL = os.environ.get("SATVIRE_API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.environ.get("SATVIRE_API_KEY", "devkey")
# Consultas periódicas a la API (ms). Por defecto 15 s; p. ej. DASH_POLL_MS=5000 para más frecuencia.
POLL_MS = max(3_000, int(os.environ.get("DASH_POLL_MS", "15000")))

app = dash.Dash(__name__)
app.title = "SAT-ViRe | Panel"


def _get(path: str):
    if os.environ.get("DASH_OFFLINE") == "1":
        raise RuntimeError("DASH_OFFLINE=1")
    r = requests.get(
        f"{API_URL}{path}",
        headers={"X-API-Key": API_KEY},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()


def fetch_predictions():
    try:
        return _get("/api/v1/predictions/latest?node_id=GLOBAL").get("items", []), None
    except Exception as exc:  # noqa: BLE001
        return [], str(exc)


def fetch_alerts():
    try:
        return _get("/api/v1/alerts/active").get("items", []), None
    except Exception as exc:  # noqa: BLE001
        return [], str(exc)


table_style = {
    "width": "100%",
    "borderCollapse": "collapse",
    "marginTop": "0.5rem",
    "fontSize": "0.9rem",
}
cell = {"border": "1px solid #ccc", "padding": "6px 10px", "textAlign": "left"}
header_cell = {**cell, "background": "#1a5f7a", "color": "#fff"}


def predictions_table(items: list) -> html.Table:
    if not items:
        return html.P("Sin predicciones (espere al worker o ejecute seed + reinicio del worker).")
    hdr = html.Tr(
        [
            html.Th("Hora (UTC)", style=header_cell),
            html.Th("P máx.", style=header_cell),
            html.Th("Nivel", style=header_cell),
            html.Th("Modelo", style=header_cell),
        ]
    )
    rows = []
    for p in items[:50]:
        rows.append(
            html.Tr(
                [
                    html.Td(p["time"][:19].replace("T", " "), style=cell),
                    html.Td(f"{float(p['probability_max']):.4f}", style=cell),
                    html.Td(str(p["alert_level"]), style=cell),
                    html.Td(p.get("model_version", ""), style=cell),
                ]
            )
        )
    return html.Table([hdr, *rows], style=table_style)


def alerts_block(items: list, err: str | None) -> html.Div:
    if err:
        return html.Div([html.Strong("Alertas: "), html.Span(err, style={"color": "#a33"})])
    if not items:
        return html.P("Sin alertas activas en las últimas 24 h.", style={"color": "#555"})
    lines = [
        html.Li(f"{a['time'][:19]} — nivel {a['alert_level']} ({a.get('channel', '')})")
        for a in items[:20]
    ]
    return html.Div([html.Strong("Alertas recientes"), html.Ul(lines)])


app.layout = html.Div(
    [
        html.H1("SAT-ViRe — Villarrica"),
        html.P("Semáforo operativo (Tabla 7 NAVIRA). Los datos se refrescan solos desde la API."),
        html.Div(id="status", style={"marginBottom": "1rem", "fontFamily": "system-ui, sans-serif"}),
        dcc.Graph(id="graph"),
        html.H2("Últimas predicciones (GLOBAL)", style={"fontSize": "1.2rem", "marginTop": "1.5rem"}),
        html.Div(id="pred_table"),
        html.H2("Alertas", style={"fontSize": "1.2rem", "marginTop": "1.5rem"}),
        html.Div(id="alerts"),
        dcc.Interval(id="tick", interval=POLL_MS, n_intervals=0),
    ],
    style={"maxWidth": "960px", "margin": "0 auto", "padding": "1rem"},
)


@app.callback(
    dash.Output("graph", "figure"),
    dash.Output("pred_table", "children"),
    dash.Output("alerts", "children"),
    dash.Output("status", "children"),
    dash.Input("tick", "n_intervals"),
)
def refresh(_):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    preds, err_p = fetch_predictions()
    alerts, err_a = fetch_alerts()

    if err_p:
        fig = go.Figure()
        fig.update_layout(title=f"Sin gráfico: {err_p}")
        status = html.Div(
            [
                html.Span(f"Última consulta: {now} — ", style={"fontWeight": "600"}),
                html.Span("API de predicciones no disponible.", style={"color": "#c0392b"}),
                html.Br(),
                html.Small(f"URL: {API_URL}"),
            ]
        )
        return fig, html.P(err_p), alerts_block([], err_a), status

    if not preds:
        fig = go.Figure()
        fig.update_layout(title="Sin predicciones aún (worker o datos insuficientes)")
        status = html.Div(
            [
                html.Span(f"Última consulta: {now} — ", style={"fontWeight": "600"}),
                html.Span("API OK; aún no hay filas en predictions.", style={"color": "#2980b9"}),
            ]
        )
        return fig, predictions_table([]), alerts_block(alerts, err_a), status

    xs = [p["time"] for p in preds][::-1]
    ys = [p["probability_max"] for p in preds][::-1]
    fig = go.Figure(data=[go.Scatter(x=xs, y=ys, mode="lines+markers", name="P máx.")])
    fig.update_layout(title="Probabilidad máxima por ciclo", yaxis_range=[0, 1])

    err_note = f" | alertas: {err_a}" if err_a else ""
    status = html.Div(
        [
            html.Span(f"Última consulta: {now} — ", style={"fontWeight": "600"}),
            html.Span(f"API OK — {len(preds)} punto(s) en ventana.{err_note}", style={"color": "#1e8449"}),
        ]
    )
    return fig, predictions_table(preds), alerts_block(alerts, err_a), status


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DASH_PORT", "8050")), debug=False)
