"""Worker periodico: inferencia TFT y registro de predicciones/alertas."""

from __future__ import annotations

import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT / "anexos" / "D_modelo_tft" / "src"))

from satvire.db import Json, get_conn  # noqa: E402

try:
    from tft_model.features import readings_to_model_frame
    from tft_model.infer import run_inference
except Exception:  # pragma: no cover
    readings_to_model_frame = None
    run_inference = None

logger = logging.getLogger("satvire.worker")
MODEL_DIR = Path(os.environ.get("TFT_MODEL_DIR", ROOT / "anexos/D_modelo_tft/models/run_quick"))
INTERVAL = int(os.environ.get("WORKER_INTERVAL_SEC", "300"))


def fetch_recent_readings() -> pd.DataFrame:
    with get_conn() as conn:
        q = """
        SELECT time AS timestamp, node_id,
               precip_mm AS precip_mm,
               lvdt_mm AS lvdt_mm
        FROM sensor_readings
        WHERE time > NOW() - INTERVAL '36 hours'
        ORDER BY time ASC
        """
        return pd.read_sql(q, conn)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if run_inference is None or readings_to_model_frame is None:
        logger.error("tft_model no importable; instale dependencias torch/darts.")
        sys.exit(1)
    while True:
        try:
            df_raw = fetch_recent_readings()
            if df_raw.empty or len(df_raw) < 400:
                logger.info("Datos insuficientes para inferencia (%s filas).", len(df_raw))
                time.sleep(INTERVAL)
                continue
            agg = (
                df_raw.groupby("timestamp", as_index=False)[["precip_mm", "lvdt_mm"]]
                .mean()
                .sort_values("timestamp")
            )
            frame = readings_to_model_frame(agg)
            prob, level = run_inference(MODEL_DIR, frame)
            now = datetime.now(timezone.utc)
            with get_conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO predictions (time, node_id, probability_max, alert_level, model_version)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (now, "GLOBAL", prob, int(level), MODEL_DIR.name),
                )
                if int(level) >= 2:
                    cur.execute(
                        """
                        INSERT INTO alerts (time, node_id, alert_level, channel, detail)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            now,
                            "GLOBAL",
                            int(level),
                            "system",
                            Json({"probability_max": prob, "model": MODEL_DIR.name}),
                        ),
                    )
            logger.info("Inferencia OK prob=%.4f nivel=%s", prob, level)
            try:
                from alerting.dispatch import dispatch

                last = agg.iloc[-1]
                dispatch(int(level), prob, float(last["precip_mm"]), float(last["lvdt_mm"]))
            except Exception as exc_dispatch:  # pragma: no cover
                logger.warning("Despacho alertas omitido: %s", exc_dispatch)
        except Exception as exc:  # pragma: no cover
            logger.exception("Fallo ciclo worker: %s", exc)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
