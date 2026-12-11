from fastapi.testclient import TestClient
from app import create_app


def test_valid_otp_within_limit(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    bad = client.post("/auth/verify-otp", json={"email": "user@acme.io", "code": "000000"})
    assert bad.status_code == 401
    ok = client.post("/auth/verify-otp", json={"email": "user@acme.io", "code": "739104"})
    assert ok.status_code == 200
    assert ok.json()["verified"] is True
