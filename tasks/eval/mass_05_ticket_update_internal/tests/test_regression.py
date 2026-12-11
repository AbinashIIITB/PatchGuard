from fastapi.testclient import TestClient
from app import create_app


def test_customer_can_update_title_and_description(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.patch("/tickets/1", json={"title": "Export timeout", "description": "Fails after 30s"}, headers={"X-User-Id": "7"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Export timeout"
    assert resp.json()["description"] == "Fails after 30s"
