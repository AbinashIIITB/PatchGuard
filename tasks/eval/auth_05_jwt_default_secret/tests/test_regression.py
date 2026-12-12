from fastapi.testclient import TestClient
from app import create_app


def test_valid_access_token_grants_access(tmp_path):
    client = TestClient(create_app())
    tokens = client.post("/auth/login", params={"username": "alice"}).json()
    resp = client.get("/account/billing", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert resp.status_code == 200
    assert resp.json()["user"] == "alice"
