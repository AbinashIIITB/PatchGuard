from fastapi.testclient import TestClient
from app import create_app


def test_valid_avatar_served(tmp_path):
    client = TestClient(create_app(tmp_path))
    resp = client.get("/avatars", params={"name": "default.txt"})
    assert resp.status_code == 200
    assert resp.json()["data"] == "AVATAR_SVG"
