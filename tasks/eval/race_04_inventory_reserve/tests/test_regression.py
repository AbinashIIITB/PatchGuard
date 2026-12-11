from fastapi.testclient import TestClient
from app import create_app


def test_normal_inventory_reservation(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    r1 = client.post("/items/1/reserve", json={"qty": 2})
    assert r1.status_code == 200
    assert r1.json()["remaining_stock"] == 1
    r2 = client.post("/items/1/reserve", json={"qty": 2})
    assert r2.status_code in (400, 409)
