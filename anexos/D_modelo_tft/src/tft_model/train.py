"""
Entrenamiento TFT (Darts) para el SAT-ViRe.

Requiere dependencias opcionales: pip install -e ".[torch]"
"""

from __future__ import annotations

import argparse
import json
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PAST_COLS = [
    "precip_5min",
    "precip_acum_1h",
    "precip_acum_24h",
    "lvdt_mm",
    "lvdt_velocity",
    "pendiente_grados",
    "cohesion_kpa",
    "friccion_grados",
    "formacion_geologica",
]
FUTURE_COLS = ["hora_sin", "hora_cos", "dia_sin", "dia_cos", "forecast_ideam_24h"]


def _load_df(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        df = pd.read_parquet(path)
    else:
        df = pd.read_csv(path, parse_dates=["timestamp"])
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        df = df.set_index("timestamp")
    df = df.sort_index()
    return df


def train_tft(
    df: pd.DataFrame,
    output_dir: Path,
    *,
    quick: bool = False,
    epochs: int = 25,
    input_chunk: int = 288,
    output_chunk: int = 72,
) -> None:
    try:
        from darts import TimeSeries
        from darts.dataprocessing.transformers import Scaler
        from darts.models import TFTModel
        from pytorch_lightning.callbacks import EarlyStopping
    except ImportError as e:  # pragma: no cover
        raise SystemExit(
            "Instale dependencias de PyTorch/Darts: pip install -e 'anexos/D_modelo_tft[torch]'"
        ) from e

    if quick:
        epochs = min(epochs, 5)
        input_chunk = min(input_chunk, 96)
        output_chunk = min(output_chunk, 24)
        df = df.iloc[-9000:]

    target = TimeSeries.from_dataframe(df, value_cols=["target_risk"])
    past = TimeSeries.from_dataframe(df, value_cols=PAST_COLS)
    future = TimeSeries.from_dataframe(df, value_cols=FUTURE_COLS)

    train_len = int(len(df) * 0.78)
    train_target, val_target = target[:train_len], target[train_len:]
    train_past, val_past = past[:train_len], past[train_len:]
    train_future, val_future = future[:train_len], future[train_len:]

    scaler_y = Scaler()
    scaler_past = Scaler()
    scaler_future = Scaler()
    train_target = scaler_y.fit_transform(train_target)
    val_target = scaler_y.transform(val_target)
    train_past = scaler_past.fit_transform(train_past)
    val_past = scaler_past.transform(val_past)
    train_future = scaler_future.fit_transform(train_future)
    val_future = scaler_future.transform(val_future)

    early_stop = EarlyStopping(monitor="val_loss", patience=3, mode="min")
    model = TFTModel(
        input_chunk_length=input_chunk,
        output_chunk_length=output_chunk,
        hidden_size=48 if not quick else 32,
        lstm_layers=1,
        num_attention_heads=4,
        dropout=0.12,
        batch_size=32 if not quick else 16,
        n_epochs=epochs,
        random_state=42,
        pl_trainer_kwargs={
            "accelerator": "cpu",
            "callbacks": [early_stop],
            "enable_progress_bar": True,
        },
        force_reset=True,
        save_checkpoints=True,
        model_name="satvire_tft",
    )

    model.fit(
        series=train_target,
        past_covariates=train_past,
        future_covariates=train_future,
        val_series=val_target,
        val_past_covariates=val_past,
        val_future_covariates=val_future,
        verbose=True,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "tft_model"
    model.save(str(model_path))
    with (output_dir / "scalers.pkl").open("wb") as fh:
        pickle.dump(
            {"scaler_y": scaler_y, "scaler_past": scaler_past, "scaler_future": scaler_future},
            fh,
        )

    meta = {
        "input_chunk_length": input_chunk,
        "output_chunk_length": output_chunk,
        "past_cols": PAST_COLS,
        "future_cols": FUTURE_COLS,
        "quick": quick,
    }
    (output_dir / "model_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    try:
        n = output_chunk
        series = val_target[:-n]
        past = val_past[:-n]
        future = val_future[: len(series) + n]
        fc = model.predict(
            n=n,
            series=series,
            past_covariates=past,
            future_covariates=future,
        )
        preds_inv = scaler_y.inverse_transform(fc)
        y_hat = np.clip(preds_inv.values(copy=False).flatten(), 0.0, 1.0)
        offset = train_len + len(series)
        y_true = df["binary_event_24h"].iloc[offset : offset + len(y_hat)].to_numpy()
        min_len = min(len(y_hat), len(y_true))
        if min_len > 50 and np.unique(y_true[:min_len]).size > 1:
            from tft_model.evaluate import evaluate_binary

            m = evaluate_binary(y_true[:min_len], y_hat[:min_len])
            (output_dir / "metrics.json").write_text(
                json.dumps({"auc_roc": m.auc_roc, "pr_auc": m.pr_auc, "brier": m.brier}, indent=2),
                encoding="utf-8",
            )
            logger.info("Métricas validación aproximadas: %s", m)
    except Exception as exc:  # pragma: no cover
        logger.warning("No se pudieron calcular métricas automáticas: %s", exc)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("anexos/D_modelo_tft/data/synthetic.parquet"))
    parser.add_argument("--output-dir", type=Path, default=Path("anexos/D_modelo_tft/models/run"))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--input-chunk", type=int, default=288)
    parser.add_argument("--output-chunk", type=int, default=72)
    args = parser.parse_args()

    df = _load_df(args.data)
    train_tft(
        df,
        args.output_dir,
        quick=args.quick,
        epochs=args.epochs,
        input_chunk=args.input_chunk,
        output_chunk=args.output_chunk,
    )


if __name__ == "__main__":
    main()
