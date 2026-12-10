from fastapi.testclient import TestClient
from app import create_app


def test_same_org_webhook_update(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.put(
        "/webhooks/1",
        json={"org_id": 1, "target_url": "https://acme.io/v2/hook"},
        headers={"X-Org-Id": "1"},
    )
    assert resp.status_code == 200
    assert client.get("/webhooks/1", headers={"X-Org-Id": "1"}).json()["target_url"] == "https://acme.io/v2/hook"
