"""Inferencia con modelo TFT entrenado (carga Darts)."""

from __future__ import annotations

import argparse
import json
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from tft_model.alert_levels import probability_to_level
from tft_model.train import FUTURE_COLS, PAST_COLS, _load_df

logger = logging.getLogger(__name__)


def run_inference(model_dir: Path, df: pd.DataFrame) -> tuple[float, object]:
    try:
        from darts import TimeSeries
        from darts.models import TFTModel
    except ImportError as e:  # pragma: no cover
        raise SystemExit("Instale dependencias torch/darts.") from e

    meta = json.loads((model_dir / "model_meta.json").read_text(encoding="utf-8"))
    n = int(meta["output_chunk_length"])
    input_chunk = int(meta["input_chunk_length"])

    with (model_dir / "scalers.pkl").open("rb") as fh:
        scalers = pickle.load(fh)
    scaler_y = scalers["scaler_y"]
    scaler_past = scalers["scaler_past"]
    scaler_future = scalers["scaler_future"]

    # PyTorch >=2.6 exige weights_only=False para checkpoints Darts/PL con hiperparámetros.
    model = TFTModel.load(
        str(model_dir / "tft_model"),
        weights_only=False,
        map_location="cpu",
    )

    target = TimeSeries.from_dataframe(df, value_cols=["target_risk"])
    past = TimeSeries.from_dataframe(df, value_cols=PAST_COLS)
    future = TimeSeries.from_dataframe(df, value_cols=FUTURE_COLS)

    target_s = scaler_y.transform(target)
    past_s = scaler_past.transform(past)
    future_s = scaler_future.transform(future)

    series = target_s[-(input_chunk + n) : -n]
    past_win = past_s[-(input_chunk + n) : -n]
    future_win = future_s[-(input_chunk + n) :]

    fc = model.predict(n=n, series=series, past_covariates=past_win, future_covariates=future_win)
    inv = scaler_y.inverse_transform(fc)
    vals = np.clip(inv.values(copy=False).flatten(), 0.0, 1.0)
    p_max = float(np.max(vals))
    level = probability_to_level(p_max)
    logger.info("P máxima en horizonte: %.4f nivel=%s", p_max, level.name)
    return p_max, level


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--data", type=Path, default=Path("anexos/D_modelo_tft/data/synthetic.parquet"))
    args = p.parse_args()
    df = _load_df(args.data)
    prob, lvl = run_inference(args.model_dir, df)
    print(json.dumps({"probability_max": prob, "alert_level": int(lvl), "alert_name": lvl.name}, indent=2))


if __name__ == "__main__":
    main()
