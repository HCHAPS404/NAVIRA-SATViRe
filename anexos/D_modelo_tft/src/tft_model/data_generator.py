"""
Generador de series sintéticas para entrenamiento bootstrap del SAT-ViRe.

Calibra patrones de precipitación bimodal (Sabana de Bogotá / Soacha) y acumulados
que exceden con mayor frecuencia los umbrales citados en el informe técnico
(25 mm/h y 80 mm/24 h) como condicionantes de remoción en masa.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def _seasonal_envelope(minutes: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Envolvente anual + refuerzos en abril (mes 4) y octubre (mes 10), en unidades arbitrarias."""
    t = minutes / (60 * 24)
    annual = 0.55 + 0.35 * np.sin(2 * np.pi * (t / 365.25 - 0.12))
    month_frac = (minutes / (60 * 24 * 30.4375)) % 12
    april = 0.25 * np.exp(-0.5 * ((month_frac - 3.5) / 0.9) ** 2)
    october = 0.22 * np.exp(-0.5 * ((month_frac - 9.5) / 0.9) ** 2)
    noise = 0.04 * rng.standard_normal(len(minutes))
    return np.clip(annual + april + october + noise, 0.15, 1.4)


def generate_frame(
    days: int = 120,
    freq_minutes: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = int((days * 24 * 60) / freq_minutes)
    idx = pd.date_range("2020-01-01", periods=n, freq=f"{freq_minutes}min", tz="UTC")
    minutes = np.arange(n, dtype=float)

    envelope = _seasonal_envelope(minutes, rng)
    # Log-Gaussian precip incremental (mm / paso)
    xi = 0.15 * rng.standard_normal(n)
    ar = np.zeros(n)
    for i in range(1, n):
        ar[i] = 0.82 * ar[i - 1] + xi[i]
    lam = np.exp(-1.2 + 0.9 * envelope + 0.35 * ar)
    lam = np.clip(lam, 1e-4, 3.0)
    precip_step = rng.gamma(shape=0.35, scale=lam / 0.35)
    precip_step = np.clip(precip_step, 0.0, 12.0)

    df = pd.DataFrame({"timestamp": idx, "precip_5min": precip_step})
    df.set_index("timestamp", inplace=True)

    df["precip_acum_1h"] = df["precip_5min"].rolling(12, min_periods=1).sum()
    df["precip_acum_24h"] = df["precip_5min"].rolling(288, min_periods=1).sum()

    # LVDT: deriva de humedad acumulada + reptación lenta
    moisture = df["precip_acum_24h"].ewm(span=36, adjust=False).mean()
    creep = np.cumsum(1e-4 + 3e-5 * rng.standard_normal(n))
    jump = np.zeros(n)
    burst = (df["precip_acum_1h"] > 18.0).astype(float)
    jump = np.convolve(burst, np.ones(18) / 18.0, mode="same") * rng.uniform(0.5, 2.5)
    lvdt_mm = 6.0 * (moisture / (moisture.quantile(0.985) + 1e-6)) + creep + jump
    lvdt_mm += 0.08 * rng.standard_normal(n)
    df["lvdt_mm"] = lvdt_mm
    df["lvdt_velocity"] = df["lvdt_mm"].diff().fillna(0.0) * (60 / freq_minutes)

    # Evento binario en ventana futura (288 pasos = 24 h)
    h = 288
    intense_1h = (df["precip_acum_1h"] > 25.0).astype(float)
    intense_24h = (df["precip_acum_24h"] > 80.0).astype(float)
    driver = np.maximum(intense_1h, intense_24h)
    future_driver = (
        pd.Series(driver, index=df.index).rolling(h, min_periods=1).sum().shift(-h + 1)
    )
    latent = (
        0.45 * (df["precip_acum_1h"] / 40.0).clip(0, 3)
        + 0.35 * (df["precip_acum_24h"] / 120.0).clip(0, 3)
        + 0.25 * (df["lvdt_velocity"].abs() / (df["lvdt_velocity"].abs().quantile(0.99) + 1e-6)).clip(0, 3)
    )
    prob = 1 / (1 + np.exp(-(latent - 1.1)))
    binary_event = ((future_driver > 0) & (rng.random(n) < prob)).astype(int)
    df["binary_event_24h"] = binary_event

    stress = (
        0.5 * (df["precip_acum_24h"] / 100.0).clip(0, 1.5)
        + 0.35 * (df["precip_acum_1h"] / 35.0).clip(0, 1.5)
        + 0.15 * (df["lvdt_velocity"].abs() / (df["lvdt_velocity"].abs().quantile(0.995) + 1e-6)).clip(0, 1.5)
    )
    df["stress_index"] = np.clip(stress + 0.05 * rng.standard_normal(n), 0.0, 1.0)

    # Covariables futuras conocidas (pronóstico operativo simulado)
    hour = df.index.hour + df.index.minute / 60.0
    df["hora_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hora_cos"] = np.cos(2 * np.pi * hour / 24.0)
    day_of_year = df.index.dayofyear
    df["dia_sin"] = np.sin(2 * np.pi * day_of_year / 365.25)
    df["dia_cos"] = np.cos(2 * np.pi * day_of_year / 365.25)
    df["forecast_ideam_24h"] = (
        df["precip_acum_24h"].rolling(288, min_periods=1).mean().shift(-288)
        + 0.6 * rng.standard_normal(n)
    ).clip(lower=0.0)

    # Estáticos por nodo (se repiten en cada fila; Darts los tomará del primer slice)
    df["pendiente_grados"] = 32.0
    df["cohesion_kpa"] = 10.0
    df["friccion_grados"] = 21.0
    df["formacion_geologica"] = 0.0  # codificada numéricamente: 0=Guaduas,1=Guadalupe,2=Cuaternario

    df["target_risk"] = df["stress_index"].shift(-36).bfill()  # ~3 h adelante suavizado

    return df.dropna()


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera dataset sintético SAT-ViRe")
    parser.add_argument("--days", type=int, default=120)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic.parquet"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df = generate_frame(days=args.days, seed=args.seed)
    df.to_parquet(args.output)
    print(f"Escrito {args.output} con {len(df)} filas.")


if __name__ == "__main__":
    main()
