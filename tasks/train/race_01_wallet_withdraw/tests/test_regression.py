from fastapi.testclient import TestClient
from app import create_app


def test_sequential_withdrawals_and_insufficient_funds(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    r1 = client.post("/wallets/1/withdraw", json={"amount_cents": 400})
    assert r1.status_code == 200
    assert r1.json()["balance_cents"] == 600

    r2 = client.post("/wallets/1/withdraw", json={"amount_cents": 700})
    assert r2.status_code in (400, 409)
    assert client.get("/wallets/1").json()["balance_cents"] == 600
