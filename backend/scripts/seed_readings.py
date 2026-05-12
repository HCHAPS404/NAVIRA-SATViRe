#!/usr/bin/env python3
"""Inserta lecturas sinteticas para pruebas del worker (no usar en produccion)."""

from __future__ import annotations

import os
import random
import sys
from datetime import datetime, timedelta, timezone

import psycopg2
from psycopg2.extras import Json

DSN = os.environ.get("DATABASE_URL", "postgresql://satvire:satvire@localhost:5432/satvire")


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    conn = psycopg2.connect(DSN)
    cur = conn.cursor()
    now = datetime.now(timezone.utc)
    rng = random.Random(42)
    for i in range(n):
        ts = now - timedelta(minutes=5 * (n - i))
        precip = max(0.0, rng.gauss(0.4, 0.9))
        lvdt = rng.gauss(0.1, 0.6) + (2.0 if precip > 2.5 else 0.0)
        cur.execute(
            """
            INSERT INTO sensor_readings (time, node_id, precip_mm, lvdt_mm, payload)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (ts, "NODO-01", precip, lvdt, Json({"seed": True})),
        )
    conn.commit()
    cur.close()
    conn.close()
    print(f"Insertadas {n} lecturas.")


if __name__ == "__main__":
    main()
