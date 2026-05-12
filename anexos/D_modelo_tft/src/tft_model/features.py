"""Construccion de marco de features a partir de lecturas crudas de la base."""

from __future__ import annotations

import pandas as pd


def readings_to_model_frame(readings: pd.DataFrame) -> pd.DataFrame:
    """
    `readings` debe contener columnas: timestamp (datetime), precip_mm (incremento 5 min),
    lvdt_mm. Replica columnas esperadas por el TFT con valores por defecto seguros.
    """
    df = readings.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.set_index("timestamp").sort_index()
    df = df.rename(columns={"precip_mm": "precip_5min", "lvdt_mm": "lvdt_mm"})
    if "precip_5min" not in df.columns:
        df["precip_5min"] = 0.0
    df["precip_acum_1h"] = df["precip_5min"].rolling(12, min_periods=1).sum()
    df["precip_acum_24h"] = df["precip_5min"].rolling(288, min_periods=1).sum()
    df["lvdt_velocity"] = df["lvdt_mm"].diff().fillna(0.0) * 12.0
    import numpy as np

    hour = df.index.hour + df.index.minute / 60.0
    df["hora_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hora_cos"] = np.cos(2 * np.pi * hour / 24.0)
    day_of_year = df.index.dayofyear
    df["dia_sin"] = np.sin(2 * np.pi * day_of_year / 365.25)
    df["dia_cos"] = np.cos(2 * np.pi * day_of_year / 365.25)
    df["forecast_ideam_24h"] = df["precip_acum_24h"].rolling(288, min_periods=1).mean().shift(-288).fillna(0.0)
    df["pendiente_grados"] = 32.0
    df["cohesion_kpa"] = 10.0
    df["friccion_grados"] = 21.0
    df["formacion_geologica"] = 0.0
    df["stress_index"] = (
        0.5 * (df["precip_acum_24h"] / 100.0).clip(0, 1.5)
        + 0.35 * (df["precip_acum_1h"] / 35.0).clip(0, 1.5)
        + 0.15 * (df["lvdt_velocity"].abs() / (df["lvdt_velocity"].abs().max() + 1e-6)).clip(0, 1.5)
    ).clip(0.0, 1.0)
    df["binary_event_24h"] = 0
    df["target_risk"] = df["stress_index"].shift(-36).bfill()
    return df.dropna()
