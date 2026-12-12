from fastapi.testclient import TestClient
from app import create_app


def test_valid_reset_token_updates_password_once(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post("/auth/reset-password", json={"token": "valid_tok_1", "new_password": "rotated_pw"})
    assert resp.status_code == 200
    assert client.get("/users/1").json()["password"] == "rotated_pw"
