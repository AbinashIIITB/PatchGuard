from fastapi.testclient import TestClient
from app import create_app


def test_authenticated_org_can_read_own_note(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/notes/1", headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Acme Standup"
