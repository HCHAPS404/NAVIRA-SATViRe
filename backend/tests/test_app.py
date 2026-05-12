import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from satvire.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    os.environ["API_KEY"] = "testkey"
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json["status"] == "ok"


@patch("satvire.app.get_conn")
def test_predictions_latest_limit(mock_get_conn, client):
    cur_obj = MagicMock()
    cur_obj.fetchall.return_value = []
    cur_cm = MagicMock()
    cur_cm.__enter__.return_value = cur_obj
    cur_cm.__exit__.return_value = None
    conn = MagicMock()
    conn.cursor.return_value = cur_cm
    outer = MagicMock()
    outer.__enter__.return_value = conn
    outer.__exit__.return_value = None
    mock_get_conn.return_value = outer

    r = client.get(
        "/api/v1/predictions/latest?node_id=GLOBAL&limit=300",
        headers={"X-API-Key": "testkey"},
    )
    assert r.status_code == 200
    call_args = cur_obj.execute.call_args[0]
    assert call_args[1] == ("GLOBAL", 300)


def test_ingest_unauthorized(client):
    r = client.post("/api/v1/ingest", json={"readings": []})
    assert r.status_code == 401


def test_ingest_empty(client):
    r = client.post("/api/v1/ingest", headers={"X-API-Key": "testkey"}, json={"readings": []})
    assert r.status_code == 400


@patch("satvire.app.get_conn")
def test_readings_recent(mock_get_conn, client):
    cur_obj = MagicMock()
    cur_obj.fetchall.return_value = [
        (
            __import__("datetime").datetime(2026, 1, 1, tzinfo=__import__("datetime").timezone.utc),
            "N1",
            1.0,
            0.2,
        ),
    ]
    cur_cm = MagicMock()
    cur_cm.__enter__.return_value = cur_obj
    cur_cm.__exit__.return_value = None
    conn = MagicMock()
    conn.cursor.return_value = cur_cm
    outer = MagicMock()
    outer.__enter__.return_value = conn
    outer.__exit__.return_value = None
    mock_get_conn.return_value = outer

    r = client.get("/api/v1/readings/recent?limit=10", headers={"X-API-Key": "testkey"})
    assert r.status_code == 200
    assert len(r.json["items"]) == 1
    assert r.json["items"][0]["node_id"] == "N1"


@patch("satvire.app.get_conn")
def test_context(mock_get_conn, client):
    cur_obj = MagicMock()
    cur_obj.fetchone.side_effect = [
        (100,),  # count 36h
        (
            __import__("datetime").datetime(2026, 1, 2, tzinfo=__import__("datetime").timezone.utc),
            "N1",
            0.5,
            0.1,
        ),
        (
            __import__("datetime").datetime(2026, 1, 3, tzinfo=__import__("datetime").timezone.utc),
            "GLOBAL",
            0.7,
            2,
            "run",
        ),
    ]
    cur_cm = MagicMock()
    cur_cm.__enter__.return_value = cur_obj
    cur_cm.__exit__.return_value = None
    conn = MagicMock()
    conn.cursor.return_value = cur_cm
    outer = MagicMock()
    outer.__enter__.return_value = conn
    outer.__exit__.return_value = None
    mock_get_conn.return_value = outer

    r = client.get("/api/v1/context", headers={"X-API-Key": "testkey"})
    assert r.status_code == 200
    body = r.json
    assert body["readings_count_36h"] == 100
    assert body["latest_reading"]["node_id"] == "N1"
    assert body["latest_prediction"]["alert_level"] == 2
    assert body["worker_interval_sec"] == 120


@patch("satvire.app.get_conn")
def test_ingest_insert(mock_get_conn, client):
    cur_cm = MagicMock()
    cur_obj = MagicMock()
    cur_cm.__enter__.return_value = cur_obj
    cur_cm.__exit__.return_value = None

    conn = MagicMock()
    conn.cursor.return_value = cur_cm

    outer = MagicMock()
    outer.__enter__.return_value = conn
    outer.__exit__.return_value = None
    mock_get_conn.return_value = outer

    payload = {"readings": [{"node_id": "N1", "rain_mm": 1.2, "lvdt_mm": 0.4}]}
    r = client.post("/api/v1/ingest", headers={"X-API-Key": "testkey"}, json=payload)
    assert r.status_code == 201
    assert r.json["inserted"] == 1
    cur_obj.execute.assert_called_once()
