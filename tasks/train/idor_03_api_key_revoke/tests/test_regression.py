from fastapi.testclient import TestClient
from app import create_app


def test_owner_can_revoke_own_api_key(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.delete("/api-keys/10", headers={"X-User-Id": "1"})
    assert resp.status_code == 200
    keys = client.get("/api-keys", headers={"X-User-Id": "1"}).json()["keys"]
    assert keys[0]["revoked"] == 1
