from fastapi.testclient import TestClient
from app import create_app


def test_can_list_and_download_own_export(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    listed = client.get("/exports", headers={"X-Org-Id": "1"}).json()["exports"]
    assert len(listed) == 1
    dl = client.get("/exports/1", headers={"X-Org-Id": "1"})
    assert dl.status_code == 200
    assert dl.json()["filename"] == "acme_q3.csv"
