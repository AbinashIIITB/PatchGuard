from fastapi.testclient import TestClient
from app import create_app


def test_public_tag_filtering(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/articles", params={"tag": "security"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    titles = [a["title"] for a in resp.json()["articles"]]
    assert titles == ["API Hardening Guide"]
