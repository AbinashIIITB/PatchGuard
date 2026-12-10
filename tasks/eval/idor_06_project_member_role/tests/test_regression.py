from fastapi.testclient import TestClient
from app import create_app


def test_org1_admin_can_update_org1_project_member(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.patch("/projects/100/members/11", json={"role": "editor"}, headers={"X-User-Id": "10"})
    assert resp.status_code == 200
    assert client.get("/projects/100/members/11").json()["role"] == "editor"
