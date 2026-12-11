from fastapi.testclient import TestClient
from app import create_app


def test_normal_user_registration(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post("/auth/register", json={"email": "new@acme.io", "full_name": "New User"})
    assert resp.status_code == 201
    assert resp.json()["role"] == "member"
    assert resp.json()["is_superuser"] is False
