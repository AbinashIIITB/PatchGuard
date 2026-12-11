from fastapi.testclient import TestClient
from app import create_app


def test_normal_order_computes_catalog_total(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post("/orders", json={"product_id": 1, "qty": 3})
    assert resp.status_code == 201
    assert resp.json()["total_cents"] == 15000
