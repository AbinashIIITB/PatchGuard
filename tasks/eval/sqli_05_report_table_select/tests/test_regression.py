from fastapi.testclient import TestClient
from app import create_app


def test_valid_group_by_dimensions(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/reports/summary", params={"group_by": "region"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["buckets"] == [
        {"bucket": "eu-west", "total_cents": 7000},
        {"bucket": "us-east", "total_cents": 8000},
    ]
