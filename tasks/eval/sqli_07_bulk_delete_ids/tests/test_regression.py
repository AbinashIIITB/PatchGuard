from fastapi.testclient import TestClient
from app import create_app


def test_bulk_archive_updates_only_requested_org_tasks(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post("/tasks/archive", json={"ids": ["1", "2"]}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["archived_count"] == 2
    tasks = client.get("/tasks", headers={"X-Org-Id": "1"}).json()["tasks"]
    assert [t["archived"] for t in tasks] == [1, 1, 0]
