from fastapi.testclient import TestClient
from app import create_app


def test_exact_api_key_succeeds(tmp_path):
    client = TestClient(create_app())
    ok = client.get("/vault/secrets", headers={"X-Api-Key": "sk_live_98a7bc41f02d"})
    assert ok.status_code == 200
    assert ok.json()["tenant"] == "acme-prod"
