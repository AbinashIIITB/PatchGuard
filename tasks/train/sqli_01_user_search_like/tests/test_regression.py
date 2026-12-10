from fastapi.testclient import TestClient
from app import create_app


def test_normal_user_search_scoped_to_org(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/users/search", params={"q": "Alice"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    users = resp.json()["users"]
    assert len(users) == 1
    assert users[0]["email"] == "alice@acme.io"

    other = client.get("/users/search", params={"q": "Eve"}, headers={"X-Org-Id": "1"})
    assert other.status_code == 200
    assert other.json()["users"] == []
