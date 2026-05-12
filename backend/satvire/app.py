"""Aplicacion Flask SAT-ViRe."""

from __future__ import annotations

import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request

from satvire.db import Json, get_conn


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
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT time, node_id, probability_max, alert_level, model_version
                FROM predictions
                WHERE node_id = %s
                ORDER BY time DESC
                LIMIT 50
                """,
                (node,),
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

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
