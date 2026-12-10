from fastapi.testclient import TestClient
from app import create_app


def test_orders_valid_sorting(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/orders", params={"sort_by": "total_cents", "order": "asc"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    totals = [o["total_cents"] for o in resp.json()["orders"]]
    assert totals == [1200, 4500, 9900]
