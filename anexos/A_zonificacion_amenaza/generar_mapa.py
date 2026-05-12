#!/usr/bin/env python3
"""
Genera mapa interactivo (Folium) para Anexo A y puntos de eventos ilustrativos.

Referencia de emplazamiento: 4.572051 N, -74.296262 (Soacha, Cundinamarca), acorde
a cartografia de trabajo del informe; validar con IGAC y capas oficiales SGC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import folium

ROOT = Path(__file__).resolve().parent


def seed_points_in_bbox(n: int, bbox: tuple[float, float, float, float], seed: int = 7) -> list[tuple[float, float]]:
    min_lon, min_lat, max_lon, max_lat = bbox
    rng = random.Random(seed)
    pts = []
    for i in range(n):
        lon = rng.uniform(min_lon, max_lon)
        lat = rng.uniform(min_lat, max_lat)
        pts.append((lon, lat, i + 1))
    return pts


def main() -> None:
    amenaza = json.loads((ROOT / "amenaza_villarrica.geojson").read_text(encoding="utf-8"))
    bbox = (-74.304012, 4.566551, -74.288512, 4.577551)
    pts = seed_points_in_bbox(47, bbox, seed=11)
    feats = []
    for lon, lat, idx in pts:
        feats.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id": idx,
                    "periodo": "2010-2022",
                    "nota": "Punto ilustrativo para visualizacion; ver SIMMA oficial",
                },
            }
        )
    coll = {"type": "FeatureCollection", "features": feats}
    (ROOT / "eventos_simma_2010_2022.geojson").write_text(json.dumps(coll, indent=2), encoding="utf-8")

    center = (4.572051, -74.296262)
    m = folium.Map(location=center, zoom_start=15, tiles="OpenStreetMap")
    folium.GeoJson(amenaza, name="Zonificacion amenaza", style_function=lambda x: {
        "fillColor": {"alta": "#d73027", "media": "#fc8d59", "baja": "#fee08b"}.get(
            x["properties"].get("amenaza", ""), "#999999"
        ),
        "color": "#333333",
        "weight": 1,
        "fillOpacity": 0.35,
    }).add_to(m)
    folium.GeoJson(coll, name="Eventos ilustrativos").add_to(m)
    folium.LayerControl().add_to(m)
    out_html = ROOT / "mapa_amenaza.html"
    m.save(str(out_html))
    print(f"Generado {out_html}")


if __name__ == "__main__":
    main()
