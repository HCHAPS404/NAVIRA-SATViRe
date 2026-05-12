"""
ETL para fuentes institucionales (IDEAM FEWS, SIMMA-SGC).

Las URLs públicas cambian y suelen exigir flujos de solicitud formal. Aquí se
definen interfaces compatibles con el generador sintético para sustituir
`generate_frame` sin modificar el worker de inferencia.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

IDEAM_FEWS_BASE = "http://www.ideam.gov.co"
SIMMA_BASE = "http://simma.sgc.gov.co"


def fetch_ideam_fews_placeholder(
    station_code: str,
    start: str,
    end: str,
) -> pd.DataFrame:
    """
    Placeholder: devuelve DataFrame vacío con columnas esperadas.

    Implementación real: descarga FEWS o servicio autorizado para la estación
    indicada (solicitud directa al IDEAM según el informe).
    """
    logger.warning(
        "IDEAM FEWS no configurado: station=%s start=%s end=%s (base %s)",
        station_code,
        start,
        end,
        IDEAM_FEWS_BASE,
    )
    return pd.DataFrame(
        columns=[
            "timestamp",
            "precip_5min",
            "precip_acum_1h",
            "precip_acum_24h",
            "forecast_ideam_24h",
        ]
    )


def fetch_simma_events_placeholder(
    municipality: str = "Soacha",
    bbox: Optional[tuple[float, float, float, float]] = None,
) -> pd.DataFrame:
    """
    Placeholder para inventario SIMMA. `bbox` opcional (min_lon, min_lat, max_lon, max_lat).
    """
    logger.warning(
        "SIMMA no configurado: municipio=%s bbox=%s (base %s)",
        municipality,
        bbox,
        SIMMA_BASE,
    )
    return pd.DataFrame(columns=["event_time", "lon", "lat", "magnitude", "type"])


def merge_with_lvdt(
    precip_df: pd.DataFrame,
    lvdt_path: Path,
) -> pd.DataFrame:
    """Une precipitación IDEAM con serie LVDT exportada desde el nodo (CSV/Parquet)."""
    lvdt = pd.read_parquet(lvdt_path) if lvdt_path.suffix == ".parquet" else pd.read_csv(lvdt_path)
    lvdt["timestamp"] = pd.to_datetime(lvdt["timestamp"], utc=True)
    out = pd.merge_asof(
        precip_df.sort_values("timestamp"),
        lvdt.sort_values("timestamp"),
        on="timestamp",
        direction="nearest",
        tolerance=pd.Timedelta("10min"),
    )
    return out
