from fastapi.testclient import TestClient
from app import create_app


def test_valid_daily_log_read(tmp_path):
    client = TestClient(create_app(tmp_path))
    resp = client.get("/logs/read", params={"day": "2026-12-01"})
    assert resp.status_code == 200
    assert resp.json()["text"] == "INFO startup ok"
