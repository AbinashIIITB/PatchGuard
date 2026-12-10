from fastapi.testclient import TestClient
from app import create_app


def test_valid_and_invalid_pin_login(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    ok = client.post("/auth/pin-login", json={"email": "staff@acme.io", "pin_code": "112233"})
    assert ok.status_code == 200
    assert ok.json()["user"]["role"] == "analyst"

    bad = client.post("/auth/pin-login", json={"email": "staff@acme.io", "pin_code": "999999"})
    assert bad.status_code == 401
