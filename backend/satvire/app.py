"""Aplicacion Flask SAT-ViRe."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, jsonify, request

from satvire.db import Json, get_conn


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _model_meta_path() -> Path:
    d = os.environ.get("TFT_MODEL_DIR", "").strip()
    if d:
        p = Path(d) / "model_meta.json"
        if p.is_file():
            return p
    return _repo_root() / "anexos/D_modelo_tft/models/run_quick/model_meta.json"


def _forecast_horizon_hours() -> dict:
    """Estima horizonte del TFT a partir de model_meta (pasos futuros × cadencia)."""
    cadence = float(os.environ.get("SENSOR_CADENCE_MIN", "5"))
    out: dict = {"output_chunk_length": None, "horizon_hours_est": None, "cadence_min": cadence}
    try:
        path = _model_meta_path()
        if not path.is_file():
            return out
        meta = json.loads(path.read_text(encoding="utf-8"))
        ocl = int(meta.get("output_chunk_length", 0) or 0)
        out["output_chunk_length"] = ocl
        if ocl > 0:
            out["horizon_hours_est"] = round(ocl * cadence / 60.0, 2)
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return out


def create_app() -> Flask:
    app = Flask(__name__)

    def require_key() -> bool:
        expected = os.environ.get("API_KEY", "devkey")
        return request.headers.get("X-API-Key") == expected

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "ts": datetime.now(timezone.utc).isoformat()})

    @app.post("/api/v1/ingest")
    def ingest():
        if not require_key():
            return jsonify({"error": "unauthorized"}), 401
        body = request.get_json(force=True, silent=False) or {}
        readings = body.get("readings", [])
        if not readings:
            return jsonify({"error": "readings vacio"}), 400
        now = datetime.now(timezone.utc)
        with get_conn() as conn, conn.cursor() as cur:
            for r in readings:
                node = r.get("node_id", "unknown")
                precip = float(r.get("rain_mm", r.get("precip_mm", 0.0)))
                lvdt = float(r.get("lvdt_mm", 0.0))
                cur.execute(
                    """
                    INSERT INTO sensor_readings (time, node_id, precip_mm, lvdt_mm, payload)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (now, node, precip, lvdt, Json(r)),
                )
        return jsonify({"inserted": len(readings)}), 201

    @app.get("/api/v1/predictions/latest")
    def latest_predictions():
        if not require_key():
            return jsonify({"error": "unauthorized"}), 401
        node = request.args.get("node_id", "GLOBAL")
        try:
            lim = min(max(int(request.args.get("limit", "200")), 1), 500)
        except ValueError:
            lim = 200
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT time, node_id, probability_max, alert_level, model_version
                FROM predictions
                WHERE node_id = %s
                ORDER BY time DESC
                LIMIT %s
                """,
                (node, lim),
            )
            rows = cur.fetchall()
        out = [
            {
                "time": r[0].isoformat(),
                "node_id": r[1],
                "probability_max": r[2],
                "alert_level": r[3],
                "model_version": r[4],
            }
            for r in rows
        ]
        return jsonify({"items": out})

    @app.get("/api/v1/alerts/active")
    def active_alerts():
        if not require_key():
            return jsonify({"error": "unauthorized"}), 401
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT time, node_id, alert_level, channel, detail
                FROM alerts
                WHERE time > NOW() - INTERVAL '24 hours'
                ORDER BY time DESC
                LIMIT 100
                """
            )
            rows = cur.fetchall()
        items = [
            {
                "time": r[0].isoformat(),
                "node_id": r[1],
                "alert_level": r[2],
                "channel": r[3],
                "detail": r[4],
            }
            for r in rows
        ]
        return jsonify({"items": items})

    @app.get("/api/v1/readings/recent")
    def readings_recent():
        if not require_key():
            return jsonify({"error": "unauthorized"}), 401
        try:
            limit = min(max(int(request.args.get("limit", "240")), 1), 2000)
        except ValueError:
            limit = 240
        node = request.args.get("node_id")
        with get_conn() as conn, conn.cursor() as cur:
            if node:
                cur.execute(
                    """
                    SELECT time, node_id, precip_mm, lvdt_mm
                    FROM sensor_readings
                    WHERE time > NOW() - INTERVAL '48 hours'
                      AND node_id = %s
                    ORDER BY time ASC
                    LIMIT %s
                    """,
                    (node, limit),
                )
            else:
                cur.execute(
                    """
                    SELECT time, node_id, precip_mm, lvdt_mm
                    FROM sensor_readings
                    WHERE time > NOW() - INTERVAL '48 hours'
                    ORDER BY time ASC
                    LIMIT %s
                    """,
                    (limit,),
                )
            rows = cur.fetchall()
        items = [
            {
                "time": r[0].isoformat(),
                "node_id": r[1],
                "precip_mm": float(r[2]),
                "lvdt_mm": float(r[3]),
            }
            for r in rows
        ]
        return jsonify({"items": items})

    @app.get("/api/v1/context")
    def operational_context():
        """Contexto para tableros: lecturas recientes, última predicción, horizonte modelo, ETA ciclo."""
        if not require_key():
            return jsonify({"error": "unauthorized"}), 401
        try:
            worker_sec = max(10, int(os.environ.get("WORKER_INTERVAL_SEC", "120")))
        except ValueError:
            worker_sec = 120
        now = datetime.now(timezone.utc)
        fh = _forecast_horizon_hours()
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM sensor_readings WHERE time > NOW() - INTERVAL '36 hours'"
            )
            (cnt36,) = cur.fetchone()
            cur.execute(
                """
                SELECT time, node_id, precip_mm, lvdt_mm
                FROM sensor_readings
                ORDER BY time DESC
                LIMIT 1
                """
            )
            lr = cur.fetchone()
            cur.execute(
                """
                SELECT time, node_id, probability_max, alert_level, model_version
                FROM predictions
                WHERE node_id = 'GLOBAL'
                ORDER BY time DESC
                LIMIT 1
                """
            )
            lp = cur.fetchone()

        latest_reading = None
        if lr:
            latest_reading = {
                "time": lr[0].isoformat(),
                "node_id": lr[1],
                "precip_mm": float(lr[2]),
                "lvdt_mm": float(lr[3]),
            }
        latest_prediction = None
        next_eta = None
        if lp:
            latest_prediction = {
                "time": lp[0].isoformat(),
                "node_id": lp[1],
                "probability_max": float(lp[2]),
                "alert_level": int(lp[3]),
                "model_version": lp[4],
            }
            try:
                t_pred = lp[0]
                if t_pred.tzinfo is None:
                    t_pred = t_pred.replace(tzinfo=timezone.utc)
                next_eta = (t_pred + timedelta(seconds=worker_sec)).isoformat()
            except (TypeError, ValueError):
                next_eta = None

        return jsonify(
            {
                "server_time_utc": now.isoformat(),
                "worker_interval_sec": worker_sec,
                "readings_count_36h": int(cnt36 or 0),
                "latest_reading": latest_reading,
                "latest_prediction": latest_prediction,
                "next_inference_eta_utc": next_eta,
                "model_forecast_horizon_hours_est": fh.get("horizon_hours_est"),
                "model_output_chunk_length": fh.get("output_chunk_length"),
                "sensor_cadence_min": fh.get("cadence_min"),
            }
        )

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
