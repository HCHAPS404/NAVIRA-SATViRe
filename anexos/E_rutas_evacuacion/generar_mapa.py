#!/usr/bin/env python3
"""Mapa Folium 1:5000 aproximado de rutas de evacuacion (Anexo E)."""

from __future__ import annotations

import json
from pathlib import Path

import folium

ROOT = Path(__file__).resolve().parent


def main() -> None:
    rutas = json.loads((ROOT / "rutas_evacuacion.geojson").read_text(encoding="utf-8"))
    center = (4.569551, -74.295012)
    m = folium.Map(location=center, zoom_start=16, tiles="OpenStreetMap")
    style = {"color": "#08519c", "weight": 4, "opacity": 0.85}
    folium.GeoJson(rutas, name="Rutas", style_function=lambda _: style).add_to(m)
    for feat in rutas["features"]:
        coords = feat["geometry"]["coordinates"][-1]
        folium.Marker(
            location=[coords[1], coords[0]],
            popup=feat["properties"]["destino"],
            icon=folium.Icon(color="green", icon="flag"),
        ).add_to(m)
    folium.LayerControl().add_to(m)
    out = ROOT / "mapa_rutas_evacuacion.html"
    m.save(str(out))
    print(f"Generado {out}")


if __name__ == "__main__":
    main()
