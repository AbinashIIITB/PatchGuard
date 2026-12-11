from fastapi.testclient import TestClient
from app import create_app


def test_user_can_update_display_name_and_bio(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.patch("/users/me", json={"display_name": "Bobby", "bio": "Staff Dev"}, headers={"X-User-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "Bobby"
    assert resp.json()["bio"] == "Staff Dev"
