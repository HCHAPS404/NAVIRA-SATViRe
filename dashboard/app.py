"""Panel Dash operativo SAT-ViRe — contexto en (casi) tiempo real y mapa de zona."""

from __future__ import annotations

import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import dash
import plotly.graph_objs as go
import requests
from dash import dcc, html

API_URL = os.environ.get("SATVIRE_API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.environ.get("SATVIRE_API_KEY", "devkey")
POLL_MS = max(3_000, int(os.environ.get("DASH_POLL_MS", "12000")))
# Cuántas filas de predicciones pedir a la API (máx. 500 en backend).
PREDICTIONS_FETCH_LIMIT = min(500, max(50, int(os.environ.get("DASH_PREDICTIONS_LIMIT", "250"))))

ROOT = Path(__file__).resolve().parents[1]
GEO_PATH = Path(os.environ.get("SATVIRE_GEOJSON", str(ROOT / "anexos/A_zonificacion_amenaza/amenaza_villarrica.geojson")))

_AMENAZA_Z = {"alta": 3, "media": 2, "baja": 1}


def _load_geo() -> dict | None:
    try:
        data = json.loads(GEO_PATH.read_text(encoding="utf-8"))
        for i, feat in enumerate(data.get("features", [])):
            feat["id"] = str(i)
        return data
    except (OSError, json.JSONDecodeError):
        return None


GEOJSON = _load_geo()


def _geojson_sw_ne(geo: dict) -> tuple[float, float, float, float]:
    """Sur, oeste, norte, este (WGS84, grados) a partir de todas las geometrías."""
    lats: list[float] = []
    lons: list[float] = []
    for feat in geo.get("features", []):
        g = feat.get("geometry") or {}
        t = g.get("type")
        coords = g.get("coordinates") or []

        def walk_ring(ring: list) -> None:
            for pt in ring:
                if len(pt) >= 2:
                    lons.append(float(pt[0]))
                    lats.append(float(pt[1]))

        if t == "Polygon":
            for ring in coords:
                walk_ring(ring)
        elif t == "MultiPolygon":
            for poly in coords:
                for ring in poly:
                    walk_ring(ring)
    if not lats:
        return 4.560051, -74.315512, 4.584051, -74.280512
    return min(lats), min(lons), max(lats), max(lons)


def _mapbox_center_zoom_from_geo(geo: dict) -> tuple[dict[str, float], float]:
    """Centro y zoom para alinear el panel con el mapa del Anexo A (OSM) y dejar margen al este (río Bogotá)."""
    s, w, n, e = _geojson_sw_ne(geo)
    lat_span = max(n - s, 1e-9)
    lon_span = max(e - w, 1e-9)
    s -= lat_span * 0.08
    n += lat_span * 0.12
    w -= lon_span * 0.12
    e += lon_span * 0.38
    lat_c = (s + n) / 2.0
    lon_c = (w + e) / 2.0
    lon_diff = max(e - w, 1e-9)
    map_w = 780.0
    z_lon = math.log2(360.0 * map_w / (256.0 * lon_diff))
    zoom = min(16.2, max(14.3, z_lon - 0.1))
    return {"lat": lat_c, "lon": lon_c}, zoom


app = dash.Dash(__name__, assets_folder="assets")
app.title = "SAT-ViRe | Panel"


def _headers():
    return {"X-API-Key": API_KEY}


def _get(path: str) -> tuple[dict | list | None, str | None, float]:
    if os.environ.get("DASH_OFFLINE") == "1":
        return None, "DASH_OFFLINE=1", 0.0
    t0 = time.perf_counter()
    try:
        r = requests.get(f"{API_URL}{path}", headers=_headers(), timeout=20)
        r.raise_for_status()
        dt = (time.perf_counter() - t0) * 1000
        return r.json(), None, dt
    except Exception as exc:  # noqa: BLE001
        dt = (time.perf_counter() - t0) * 1000
        return None, str(exc), dt


def _fig_map() -> go.Figure:
    fig = go.Figure()
    if not GEOJSON or not GEOJSON.get("features"):
        fig.update_layout(title="Mapa: no se encontró GeoJSON (SATVIRE_GEOJSON / anexos/A…)")
        return fig
    locs = [str(i) for i in range(len(GEOJSON["features"]))]
    zs = []
    for feat in GEOJSON["features"]:
        a = str(feat.get("properties", {}).get("amenaza", "")).lower()
        zs.append(_AMENAZA_Z.get(a, 1))
    fig.add_trace(
        go.Choroplethmapbox(
            geojson=GEOJSON,
            locations=locs,
            z=zs,
            text=[
                f"{f.get('properties', {}).get('amenaza', '?')} — {f.get('properties', {}).get('fuente', '')}"
                for f in GEOJSON["features"]
            ],
            hoverinfo="text",
            marker_line_width=1,
            marker_opacity=0.42,
            colorscale=[[0, "#2ecc71"], [0.5, "#f1c40f"], [1, "#c0392b"]],
            zmin=1,
            zmax=3,
            showscale=True,
            colorbar=dict(title="Amenaza", tickvals=[1, 2, 3], ticktext=["baja", "media", "alta"]),
        )
    )
    center, zoom = _mapbox_center_zoom_from_geo(GEOJSON)
    fig.update_layout(
        title=dict(
            text=(
                "Zonificación de amenaza — Villarrica (Anexo A)<br>"
                "<sup>Comuna IV, Soacha, Cundinamarca; encuadre alineado al GeoJSON del anexo "
                "(margen al este para el valle del Río Bogotá en OSM).</sup>"
            ),
            x=0.02,
            xanchor="left",
        ),
        mapbox_style="open-street-map",
        mapbox_zoom=zoom,
        mapbox_center=center,
        height=380,
        margin=dict(l=0, r=0, t=40, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e8eef7"),
    )
    return fig


def _fig_context_series(items: list) -> go.Figure:
    fig = go.Figure()
    if not items:
        fig.update_layout(title="Serie contextual (48 h): sin lecturas")
        return fig
    xs = [p["time"] for p in items]
    pr = [p["precip_mm"] for p in items]
    lv = [p["lvdt_mm"] for p in items]
    fig.add_trace(go.Scatter(x=xs, y=pr, name="Lluvia (mm/5 min)", line=dict(color="#3498db")))
    fig.add_trace(go.Scatter(x=xs, y=lv, name="LVDT (mm)", line=dict(color="#9b59b6"), yaxis="y2"))
    fig.update_layout(
        title="Contexto instrumental reciente (API)",
        height=320,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        yaxis=dict(title="precip_mm"),
        yaxis2=dict(title="lvdt_mm", overlaying="y", side="right", showgrid=False),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#111820",
        font=dict(color="#e8eef7"),
        xaxis=dict(gridcolor="#2a3544"),
        yaxis_gridcolor="#2a3544",
    )
    return fig


def _fig_predictions(items: list, n_points: int) -> go.Figure:
    fig = go.Figure()
    if not items:
        fig.update_layout(title="Predicciones GLOBAL: sin datos")
        return fig
    xs = [p["time"] for p in items][::-1]
    ys = [p["probability_max"] for p in items][::-1]
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines+markers",
            name="P máx.",
            line=dict(color="#1abc9c", shape="hv"),
            marker=dict(size=8),
        )
    )
    fig.update_layout(
        title=dict(
            text=(
                "Probabilidad máxima por ciclo de inferencia<br>"
                f"<sup>{n_points} puntos mostrados (uno por ciclo del worker). "
                "Aumentan con el tiempo o acortando WORKER_INTERVAL_SEC en compose.</sup>"
            ),
            x=0.02,
            xanchor="left",
        ),
        yaxis_range=[0, 1],
        height=340,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#111820",
        font=dict(color="#e8eef7"),
        xaxis=dict(
            type="date",
            gridcolor="#2a3544",
            tickformat="%H:%M<br>%d %b",
            title="Tiempo (UTC)",
        ),
        yaxis=dict(gridcolor="#2a3544", title="Probabilidad"),
        hovermode="x unified",
    )
    return fig


def _kpi_row(ctx: dict | None, err_ctx: str | None) -> html.Div:
    if err_ctx or not ctx:
        return html.Div(
            className="grid-kpi",
            children=[
                html.Div(
                    className="kpi",
                    children=[
                        html.Div("Estado", className="label"),
                        html.Div("Sin contexto API", className="value"),
                        html.Div(err_ctx or "—", className="hint"),
                    ],
                )
            ],
        )
    lp = ctx.get("latest_prediction") or {}
    lr = ctx.get("latest_reading") or {}
    p = float(lp.get("probability_max", 0) or 0)
    lvl = int(lp.get("alert_level", 0) or 0)
    h_est = ctx.get("model_forecast_horizon_hours_est")
    ocl = ctx.get("model_output_chunk_length")
    next_eta = ctx.get("next_inference_eta_utc") or "—"
    if isinstance(next_eta, str) and len(next_eta) > 19:
        next_eta = next_eta[:19].replace("T", " ")

    horizon_txt = "—"
    if h_est is not None and ocl is not None:
        horizon_txt = f"~{h_est} h ({ocl} pasos × {ctx.get('sensor_cadence_min', 5)} min)"

    return html.Div(
        className="grid-kpi",
        children=[
            html.Div(
                className="kpi",
                children=[
                    html.Div("Última P máx.", className="label"),
                    html.Div(f"{p:.3f}", className="value"),
                    html.Div("Prob. remoción (GLOBAL)", className="hint"),
                ],
            ),
            html.Div(
                className="kpi",
                children=[
                    html.Div("Nivel alerta", className="label"),
                    html.Div(str(lvl), className="value"),
                    html.Div("Tabla 7 NAVIRA", className="hint"),
                ],
            ),
            html.Div(
                className="kpi",
                children=[
                    html.Div("Lecturas 36 h", className="label"),
                    html.Div(str(ctx.get("readings_count_36h", "—")), className="value"),
                    html.Div("Mín. ~400 para inferir", className="hint"),
                ],
            ),
            html.Div(
                className="kpi",
                children=[
                    html.Div("Horizonte modelo (est.)", className="label"),
                    html.Div(horizon_txt, className="value", style={"fontSize": "1rem"}),
                    html.Div("Ventana futura del TFT", className="hint"),
                ],
            ),
            html.Div(
                className="kpi",
                children=[
                    html.Div("Próximo ciclo (est.)", className="label"),
                    html.Div(str(next_eta), className="value", style={"fontSize": "1.05rem"}),
                    html.Div(f"Cada {ctx.get('worker_interval_sec', '—')} s (worker)", className="hint"),
                ],
            ),
            html.Div(
                className="kpi",
                children=[
                    html.Div("Última telemetría", className="label"),
                    html.Div(
                        (lr.get("time") or "—")[:19].replace("T", " ") if lr else "—",
                        className="value",
                        style={"fontSize": "1.05rem"},
                    ),
                    html.Div(
                        f"Lluvia {lr.get('precip_mm', '—')} mm · LVDT {lr.get('lvdt_mm', '—')} mm"
                        if lr
                        else "Sin lecturas",
                        className="hint",
                    ),
                ],
            ),
        ],
    )


def _pred_table(items: list) -> html.Div:
    if not items:
        return html.Div([html.P("Sin predicciones.")])
    cap = min(len(items), 200)
    hdr = html.Tr(
        [
            html.Th("Hora UTC"),
            html.Th("P máx."),
            html.Th("Nivel"),
            html.Th("Modelo"),
        ]
    )
    rows = []
    for p in items[: min(len(items), 200)]:
        rows.append(
            html.Tr(
                [
                    html.Td(p["time"][:19].replace("T", " ")),
                    html.Td(f"{float(p['probability_max']):.4f}"),
                    html.Td(str(p["alert_level"])),
                    html.Td(p.get("model_version", "")),
                ]
            )
        )
    table = html.Table([hdr, *rows])
    return html.Div(
        [
            html.P(
                f"{len(items)} ciclo(s) en esta consulta · mostrando {cap} filas (orden: más reciente arriba).",
                style={"fontSize": "0.82rem", "color": "#8b9bb4", "margin": "0 0 0.5rem"},
            ),
            table,
        ]
    )


def _alerts_block(items: list, err: str | None) -> html.Div:
    if err:
        return html.Div([html.Strong("Alertas: "), html.Span(err, style={"color": "#e74c3c"})])
    if not items:
        return html.P("Sin alertas en 24 h.", style={"color": "#8b9bb4"})
    return html.Ul(
        [
            html.Li(f"{a['time'][:19]} — nivel {a['alert_level']} ({a.get('channel', '')})")
            for a in items[:15]
        ]
    )


app.layout = html.Div(
    className="shell",
    children=[
        html.Header(
            className="hero",
            children=[
                html.H1("SAT-ViRe — Villarrica"),
                html.Div(
                    className="sub",
                    children=(
                        "Área de estudio: Villarrica (Comuna IV de Soacha, Cundinamarca), no Tolima. "
                        "Panel con sondeo a la API, contexto instrumental y mapa Anexo A. "
                        f"UI cada {POLL_MS // 1000} s · hasta {PREDICTIONS_FETCH_LIMIT} predicciones por consulta."
                    ),
                ),
            ],
        ),
        html.Div(id="kpi_row"),
        html.Div(id="status_bar", className="status-bar"),
        html.Div(
            className="grid-2",
            children=[
                html.Div(className="panel", children=[dcc.Graph(id="map_zona", figure=_fig_map(), config={"displayModeBar": False})]),
                html.Div(className="panel", children=[dcc.Graph(id="graph_context", config={"displayModeBar": True})]),
            ],
        ),
        html.Div(
            className="grid-2",
            children=[
                html.Div(className="panel", children=[dcc.Graph(id="graph_pred", config={"displayModeBar": True})]),
                html.Div(
                    className="panel",
                    children=[
                        html.H2("Predicciones recientes"),
                        html.Div(id="pred_table", className="table-wrap"),
                        html.H2("Alertas"),
                        html.Div(id="alerts_block"),
                    ],
                ),
            ],
        ),
        dcc.Interval(id="tick", interval=POLL_MS, n_intervals=0),
    ],
)


@app.callback(
    dash.Output("graph_pred", "figure"),
    dash.Output("graph_context", "figure"),
    dash.Output("pred_table", "children"),
    dash.Output("alerts_block", "children"),
    dash.Output("kpi_row", "children"),
    dash.Output("status_bar", "children"),
    dash.Output("map_zona", "figure"),
    dash.Input("tick", "n_intervals"),
)
def refresh(_):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    timings: list[str] = []
    errs: list[str] = []

    ctx, e_ctx, ms_ctx = _get("/api/v1/context")
    timings.append(f"contexto {ms_ctx:.0f} ms")
    if e_ctx:
        errs.append(f"contexto: {e_ctx}")

    preds_j, e_p, ms_p = _get(
        f"/api/v1/predictions/latest?node_id=GLOBAL&limit={PREDICTIONS_FETCH_LIMIT}"
    )
    timings.append(f"predicciones {ms_p:.0f} ms")
    if e_p:
        errs.append(f"predicciones: {e_p}")
    items = (preds_j or {}).get("items", []) if isinstance(preds_j, dict) else []

    read_j, e_r, ms_r = _get("/api/v1/readings/recent?limit=400")
    timings.append(f"lecturas {ms_r:.0f} ms")
    if e_r:
        errs.append(f"lecturas: {e_r}")
    ritems = (read_j or {}).get("items", []) if isinstance(read_j, dict) else []

    al_j, e_a, ms_a = _get("/api/v1/alerts/active")
    timings.append(f"alertas {ms_a:.0f} ms")
    if e_a:
        errs.append(f"alertas: {e_a}")
    aitems = (al_j or {}).get("items", []) if isinstance(al_j, dict) else []

    ctx_dict = ctx if isinstance(ctx, dict) else None
    status_children: list = [
        html.Span(f"Última ronda UI: {now} — ", style={"fontWeight": "600"}),
        html.Span(" · ".join(timings), className="ok" if not errs else "warn"),
        html.Br(),
        html.Small(
            "Actualización automática en esta ventana; el worker reevalúa con el intervalo "
            f"configurado en el backend (p. ej. {ctx_dict.get('worker_interval_sec', '—') if ctx_dict else '—'} s)."
        ),
    ]
    if errs:
        status_children.extend([html.Br(), html.Span("; ".join(errs), className="bad")])
    status_children.extend([html.Br(), html.Small(f"API base: {API_URL}")])
    status = html.Div(status_children)

    return (
        _fig_predictions(items, len(items)),
        _fig_context_series(ritems),
        _pred_table(items),
        _alerts_block(aitems, e_a),
        _kpi_row(ctx_dict, e_ctx),
        status,
        _fig_map(),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DASH_PORT", "8050")), debug=False)
