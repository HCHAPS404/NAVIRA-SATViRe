"""Conexion a TimescaleDB."""

from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import Json


def get_dsn() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql://satvire:satvire@localhost:5432/satvire",
    )


@contextmanager
def get_conn():
    conn = psycopg2.connect(get_dsn())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


__all__ = ["get_conn", "Json", "get_dsn"]
