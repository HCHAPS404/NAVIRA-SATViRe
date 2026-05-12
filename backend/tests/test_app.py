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


def test_ingest_unauthorized(client):
    r = client.post("/api/v1/ingest", json={"readings": []})
    assert r.status_code == 401


def test_ingest_empty(client):
    r = client.post("/api/v1/ingest", headers={"X-API-Key": "testkey"}, json={"readings": []})
    assert r.status_code == 400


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
