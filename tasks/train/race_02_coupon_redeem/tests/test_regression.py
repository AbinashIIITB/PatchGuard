from fastapi.testclient import TestClient
from app import create_app


def test_single_redeem_then_exhausted(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    r1 = client.post("/coupons/redeem", json={"code": "WELCOME50", "user_id": 1})
    assert r1.status_code == 200
    r2 = client.post("/coupons/redeem", json={"code": "WELCOME50", "user_id": 2})
    assert r2.status_code in (400, 409)
